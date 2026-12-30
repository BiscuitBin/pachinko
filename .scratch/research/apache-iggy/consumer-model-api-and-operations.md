# Apache Iggy: Consumer Model, API, and Operations

This report describes how Apache Iggy handles consumers, publishing, wire protocols, client
resilience, security, configuration, observability, and benchmarking. It reads Apache Iggy at
pin `9dd8a454f0aea89c19c649f32d164528fdc0a8ff` (server `0.10.1-edge.17`,
`core/server/Cargo.toml:20`) and compares it against a full checkout of release tag
`server-0.10.0` (commit `91e0206367aad2d30259f7d45203832b08ae84e7`). All files were read on
2026-12-29, and nothing from Iggy was built, installed, or run. Four starting paths differ from
the initial list: `core/connectors/` redirects to another repository
(`core/connectors/README.md:1-4`), `core/web_ui/` replaced `web/`, deferred polling sits in
`core/shard/src/poll/deferred.rs` and `core/server/src/dispatch/fetch.rs`, and
`core/binary_protocol/src/framing.rs` is unused on the wire.

## Summary

- **Consumer-group handovers drain in-flight work before fencing the old owner.** During a
  rebalance, new polls from the outgoing member fail immediately while offset commits stay open
  until drain or a 30-second deadline, after which a replicated generation fence rejects late
  commits `[released]` (`core/metadata/src/stm/stream/groups.rs:151-182`,
  `core/partitions/src/iggy_partition/construction.rs:538-572`).
- **Consumer liveness tracks network heartbeats rather than message-processing progress.** A
  server expires silent sessions when heartbeat checks are on, and no maximum poll interval
  was found, which suggests (inference) that a stalled handler keeps its partitions while the
  background pinger runs `[released]` (`core/server/src/dispatch/host.rs:216-232`,
  `core/sdk/src/clients/client.rs:1279-1308`).
- **Consumer progress is one offset per consumer or group per partition, with no per-message
  queue primitives.** Iggy supports manual, server-on-read, and periodic client commits, and has
  no server-side per-message ack, nack, retry queue, dead-letter queue, delay, priority, or
  visibility timeout `[released]` (`core/common/src/types/message/poll_options.rs:34-87`).
- **Topics are immutable append-only logs with bounded retry deduplication rather than key
  updates.** Iggy never compacts records or deduplicates message IDs; instead, it pairs session
  deduplication with an opt-in per-partition producer table where each partition keeps five
  batches for up to 4,096 producers, dropped after 24 idle hours `[released]`
  (`core/partitions/src/producer_state.rs:35-45`, `docs/gateways/kafka.mdx:76`).
- **Live binary transports share fixed 256-byte consensus headers.** TCP, QUIC, and WebSocket
  `[released]`, and Linux shared-memory IPC `[master]`, share 256-byte request, reply, and
  eviction headers (`core/binary_protocol/src/consensus/header.rs:67,327,707`,
  `core/configs/src/server_config/ipc.rs:36`).
- **HTTP omits stateful consumer-group membership and moves committing long polls onto POST.**
  HTTP has no persistent connection; it authenticates each request with a bearer token, keeps a
  server-side session, refuses consumer-group polls, and requires `POST` for committing
  deferred polls so proxies do not resend state-changing `GET` requests `[released]`
  (`core/server/src/http/handlers.rs:1414-1451`, `docs/server/configuration.mdx:124`).
- **Consumers wait for new messages via bounded server-side long polling rather than server
  push.** Waiters park on shards with cross-shard mirrors and wait-count and memory budgets,
  refusing excess waits cleanly without moving offsets `[released]`
  (`core/shard/src/poll/deferred.rs:296-351,693-757`, `core/server/config.toml:997-1018`).
- **The Rust client separates safe retries from uncertain outcomes and blocks uncertain read
  lanes.** Safe refusals retry up to a deadline, while a lost reply on a server-committing poll
  blocks that partition until a late reply settles it or the caller abandons the operation
  `[released]` (`core/common/src/error/iggy_error.rs:215-224`,
  `core/sdk/src/driver.rs:321-325,1638-1696`).
- **Every transport requires sign-in and shares the permission checks, while TLS covers network
  transports only.** TLS is mandatory on QUIC and off by default on TCP, WebSocket, and HTTP
  (absent on shared-memory IPC), at-rest encryption is optional and per stream `[released]`,
  and master adds active session revocation and TCP-only client certificates `[master]`
  (`docs/server/security.mdx:8-112,155`, `core/server/src/http/jwt.rs:27-33,227-229`).
- **Configuration layers embedded defaults, an optional file, and environment overrides with no
  live reload.** Obsolete keys always halt boot, whereas release builds warn and continue on
  unknown `IGGY_` environment variables despite docs saying they reject startup `[released]`
  (`core/configs/src/configs_impl/file_provider.rs:148-263`,
  `docs/server/configuration.mdx:63`).
- **Iggy's benchmark harness runs closed-loop actors without coordinated-omission correction.**
  Producers time each batch before awaiting their rate limiter, so server stalls lower
  throughput instead of inflating latency with scheduled wait time `[released]`
  (`core/bench/src/actors/producer/benchmark_producer.rs:121-135`,
  `core/bench/src/utils/rate_limiter.rs:32-35`).

## Terms

| Term | Plain meaning in Iggy |
| --- | --- |
| Viewstamped Replication (VSR) | Consensus protocol replicating metadata and partition logs across servers without an external coordinator. |
| Primary and backup | Inside one replicated group, the primary orders writes and serves linearizable reads while backups replicate it. |
| Shard | Pinned single-threaded async worker thread owning a slice of partitions; shard 0 also hosts metadata and HTTP. |
| Stream, topic, and partition | Three-level hierarchy where streams group topics and topics split into numbered append-only partition logs. |
| Offset | Monotonic integer position of one message inside a partition, starting at zero and never reused. |
| Consumer and consumer group | A standalone consumer picks partitions manually; a consumer group assigns partitions exclusively across joined members. |
| Session and bind secret | Logical binary client identity surviving dropped sockets when a new link presents its 32-byte bind secret. |
| Pending revocation | Handover state where an outgoing member cannot poll a partition but may still commit offsets while draining. |
| Generation | Rebalance sequence number installed on a partition so late requests from a revoked member are rejected. |
| Incarnation | Partition creation revision that changes if a deleted stream, topic, or partition ID is recreated. |
| Deferred poll | Long-poll request parked on the server until enough messages arrive, bytes fill, or the wait deadline expires. |
| Durability (`replicated` or `persisted`) | Create-time topic choice between quorum-in-memory acknowledgement or disk-synced acknowledgement. |
| Personal Access Token (PAT) | Long-lived bearer token stored as a BLAKE3 hash in metadata for binary login or HTTP access. |

## Delivery model and consumer groups

Iggy organizes messages into append-only logs split into partitions for parallelism. Streams
act as namespaces, topics hold records of one kind, and partitions hold the ordered logs and
consumer offsets. Workers sharing a topic join a consumer group so the metadata primary divides
partitions exclusively among them.

Stream, topic, and partition IDs start at zero, and deleting streams, topics, or the highest
partitions lets their IDs be reused (`docs/introduction/concepts.mdx:22-48`, `[released]`).
Consumer-group IDs inside a topic come from a monotonic counter (`next_consumer_group_id`) and
are never reused, preventing a recreated group from inheriting old offsets
(`core/metadata/src/stm/consumer_group.rs:24-27,634-636`, `[released]`).

Three consumer kinds exist on the wire (`core/server/src/dispatch/partition.rs:65`,
`[released]`):

| Kind | Membership model | Polling and offset rules | Citation |
| --- | --- | --- | --- |
| `Consumer` | Standalone caller with no exclusivity | Caller picks any partition; offsets key on consumer ID | `core/server/src/dispatch/partition.rs:65,1966-1998` |
| `ConsumerGroup` | Server-managed exclusive assignment | Polls and offset commits fenced to the installed owner | `core/metadata/src/stm/consumer_group.rs:65-77` |
| `ExternalGroup` | Externally coordinated (Kafka gateway) | Offset store, get, delete allowed; polling returns `FeatureUnavailable` | `core/server/src/dispatch/partition.rs:1015,1296-1297,1966-1968` |

When membership or partition count changes, `ConsumerGroup::rebalance_members` computes a
sticky-fair assignment (`core/metadata/src/stm/consumer_group.rs:191-271,382-440`,
`[released]`). Each member gets the partition count divided by the member count, while
remainder partitions stay with members already holding the most partitions to limit churn. Five
metadata mutations trigger a rebalance: member join, member leave, member removal or expired
`Logout`, consumer-group session refresh, and adding or deleting partitions
(`core/metadata/src/stm/consumer_group.rs:770,920,1053,1324`,
`core/metadata/src/stm/stream/handlers.rs:1250,1423`, `[released]`).

Rebalances move ownership in two phases rather than cutting over instantaneously.
`rebalance_members` records a `PendingOwnership` entry holding the successor, the rebalance's
metadata operation number, creation timestamp, and a `skip_drain` flag
(`core/metadata/src/stm/consumer_group.rs:65-77,263-268`). Until handover finishes, the
outgoing member keeps the partition in its assigned list and in `pending_revocations`
(`core/metadata/src/stm/consumer_group.rs:120,442-457`). That lets the outgoing member commit
in-flight batches while any new poll fails and forces an assignment refresh
(`core/metadata/src/stm/stream/groups.rs:171-182`).

## Exclusivity, liveness, and fencing

Keeping two group members from reading or overwriting offsets on one partition requires both a
fencing token and a liveness detector. Iggy splits fencing across the metadata primary and each
partition primary, carrying the fencing token onto the client. Liveness relies on network
heartbeats rather than application-level processing deadlines.

```mermaid
sequenceDiagram
    participant Old as Outgoing Member
    participant Meta as Metadata Primary (Shard 0)
    participant Part as Partition Primary
    participant New as Successor Member

    Note over Meta: Rebalance writes PendingOwnership (generation = metadata_op)
    Old->>Part: PollMessages or FetchMessages
    Part-->>Old: ConsumerGroupPartitionNotOwned (poll fenced)
    Old->>Part: StoreConsumerOffset (in-flight drain)
    Part-->>Old: OK (drain allowed)
    Note over Part: Drained, skip_drain, or 30s rebalancing_timeout reached
    Part->>Part: Replicate InstallConsumerGroupOwner (client, session, generation)
    Part->>Meta: CompleteConsumerGroupRevocation
    Note over Meta: Successor becomes active owner
    Old->>Part: Late StoreConsumerOffset (stale generation)
    Part-->>Old: ConsumerGroupPartitionNotOwned (fenced)
    New->>Part: PollMessages and StoreConsumerOffset (new generation)
    Part-->>New: OK
```

### Fencing tokens on client and server

Every consumer-group poll reply returns a `PartitionContext` holding the partition's
`incarnation`, installed `owner_generation`, and server `metadata_op`
(`core/binary_protocol/src/primitives/partition_history.rs:24-38`, `[released]`). Clients keep
that context across retries and delayed offset commits, sending it back on multi-partition
fetches (`core/common/src/traits/binary_impls/messages.rs:525-534`) and offset commits
(`core/common/src/traits/binary_impls/consumer_offsets.rs:57`). On the server,
`fence_poll_context` checks polls by returning retryable `TransientNotAccepted` if local
metadata lags `metadata_op`, `HistoryUnavailable` if `incarnation` differs, and
`ConsumerGroupPartitionNotOwned` if `owner_generation` differs
(`core/server/src/dispatch/partition.rs:1580-1598`, `[released]`); offset commits are fenced in
the partition log by `matches_consumer_owner` below.

Before reaching the partition log, `Streams::consumer_group_fence` checks metadata with a
`require_pollable` flag (`core/metadata/src/stm/stream/groups.rs:151-182`,
`core/server/src/dispatch/partition.rs:1985-1998`, `[released]`). Polls pass `true` to reject
pending-revoked partitions immediately, while offset commits pass `false` so draining members
can commit in-flight work.

On each partition shard, `reconcile_pending_revocations` waits to replicate
`InstallConsumerGroupOwner` until one of three conditions holds
(`core/server/src/partition_reconciler/consumer_groups.rs:338-390`,
`core/server/src/partition_reconciler.rs:978-982`, `[released]`):

- `skip_drain` is set because the outgoing member explicitly left or its session expired.
- `consumer_group_drained` holds: no polls are in flight, and either the member never polled
  since installation or its committed offset caught up to its last polled offset
  (`core/partitions/src/iggy_partition/construction.rs:578-608`).
- Wall-clock time exceeds `consumer_group.rebalancing_timeout`, which defaults to `30s` and
  cannot be zero (`core/server/config.toml:24`,
  `core/configs/src/server_config/validators.rs:516-521`).

Once `InstallConsumerGroupOwner` commits in the partition log, a local replica relays internal
operation `CompleteConsumerGroupRevocation` back to metadata to promote the successor
(`core/metadata/src/stm/consumer_group.rs:298-336`). Direct client traffic cannot invoke it
because `is_client_allowed` rejects internal operations
(`core/binary_protocol/src/consensus/operation.rs:233,394-395`,
`core/metadata/src/impls/metadata/replication.rs:106-110`). Inter-node forwarding accepts it only
from a cluster voter or learner (`core/shard/src/sender_binding.rs:474-503`). Each installed
`ConsumerGroupOwner` records `client_id`, `session`, and `generation`, set to the rebalance's
`metadata_op` (`core/metadata/src/stm/consumer_group.rs:218-222`).

After installation commits, `matches_consumer_owner` enforces exact equality on `generation`,
`client_id`, and `session` (`core/partitions/src/iggy_partition/construction.rs:538-572`,
`core/partitions/src/iggy_partition/requests.rs:1370-1392,1802-1818`). A writer sending
`owner_generation` zero is bound server-side by `captured_offset_owner` only if the installed
`metadata_op` is at or below the request's `minimum_metadata_op`
(`core/partitions/src/iggy_partition/construction.rs:524-536`). Any late commit from a revoked
member therefore fails with `ConsumerGroupPartitionNotOwned` rather than overwriting the
successor's cursor.

### Liveness timeouts and stalled consumers

Two server loops driven by `[heartbeat]` and `[consumer_group]` detect dead or silent members
(`core/server/src/boot/mod.rs:2010-2030,2406-2432`, `[released]`):

| Setting | Default | Role | Citation |
| --- | --- | --- | --- |
| `heartbeat.enabled` | `true` | Gates both per-shard link eviction and stale-session exclusion from shard-0 reports | `core/server/src/boot/mod.rs:2010-2030`, `core/server/src/dispatch/host.rs:216-232` |
| `heartbeat.interval` | `"30 s"` | Expected client heartbeat interval | `core/server/config.toml:384` |
| `HeartbeatConfig::session_timeout()` | `36 s` | Lease expiry threshold (1.2 times `heartbeat.interval`) | `core/configs/src/common/server.rs:120-126` |
| `consumer_group.heartbeat_interval` | `"5s"` | Cadence of server `ConsumerSessionHeartbeat` batches | `core/server/config.toml:27`, `core/configs/src/common/server.rs:132-143` |
| `consumer_group.rebalancing_timeout` | `"30s"` | Forced handover deadline when a member does not drain | `core/server/config.toml:24` |

When `heartbeat.enabled` is true, each shard runs `run_heartbeat_verifier` to evict stale
group-member links with `EvictionReason::StaleClient` while sparing idle non-group admin links
(`core/server/src/dispatch/session_ops.rs:447-520`). Eviction drops only that socket binding,
not the logical session (`docs/server/configuration.mdx:378`). Every five seconds, shard 0 runs
`consumer_group::liveness::run` to gather live sessions across shards and send
`ConsumerSessionHeartbeat` batches to the metadata primary
(`core/server/src/consumer_group/liveness.rs:94-157,509-590,1669-1695`). Each shard filters its
list using `heartbeat.session_timeout()` when `heartbeat.enabled` is true, or `Duration::MAX`
when false (`core/server/src/dispatch/host.rs:216-232`).

The metadata primary tracks volatile `ConsumerGroupLiveness` leases in memory and commits an
expired `Logout` after 36 unreported seconds, deferring expiry if any shard returned an
incomplete report (`core/server/src/consumer_group/lease.rs:170-196,292-307,349-370`,
`core/server/src/consumer_group/liveness.rs:1641-1643`). This yields two operational outcomes
(`core/server/config.toml:365-374`):

- With `heartbeat.enabled` on, a silent binary connection stops renewing and loses its session
  after roughly 2.4 times `heartbeat.interval` (about 72 seconds), forcing a rebalance and
  re-login. Idle HTTP sessions expire on the same 2.4-times horizon regardless of
  `heartbeat.enabled`.
- With `heartbeat.enabled` off, a client host that dies without closing its socket keeps its
  session and partitions; TCP and WebSocket set no keepalive, and only QUIC closes such a
  connection after `quic.max_idle_timeout`.

Once a session ends, shard 0 runs partition-wide `RetireSession` and `FinalizeSession` barriers
before freeing VSR client-table slots
(`core/server/src/consumer_group/liveness.rs:356,1303-1325,1551`).

**No processing-liveness timeout found:** Searches across `core/`, `docs/`, and `foreign/` for
`max.?poll.?interval|processing.?timeout|idle.?member` found no maximum poll interval or
handler deadline. The only hit is a test name for members holding zero partitions
(`core/integration/tests/data_integrity/verify_consumer_group_partition_assignment/distribution.rs:494`).
The Rust SDK sends heartbeats from a dedicated background task spawned in
`IggyClient::start_heartbeat` (`core/sdk/src/clients/client.rs:1279-1308`). This suggests
(inference) that a consumer whose message handler stalls keeps its session alive and retains
its partitions until another event triggers a rebalance.

## Progress, offsets, and delivery semantics

Iggy tracks consumer progress solely as one integer offset per consumer (or group) and
partition. Consumers read sequentially from a chosen offset and save checkpoints, so a new
consumer after a crash resumes from the last stored offset. The broker keeps no per-message
state after records enter a partition.

`WirePollingStrategy` supports five `[released]` starting points — `Offset`, `Timestamp`,
`First`, `Last`, and `Next` (one past the stored offset, or zero if none) — plus `[master]`
`ChainFrom` and `ChainAfter` for pipelined multi-partition fetches
(`core/binary_protocol/src/primitives/polling_strategy.rs:22-41,100-121`). The Rust SDK offers
three offset-commit policies in `CommitPolicy`
(`core/common/src/types/message/poll_options.rs:34-87`, `[released]`):

| Policy | When offsets are stored | Consequence on crash or handler error | Citation |
| --- | --- | --- | --- |
| `CommitPolicy::Manual` (default) | Caller invokes `commit` explicitly | At-least-once; crash redelivers records after the last commit | `core/common/src/types/message/poll_options.rs:34-37` |
| `CommitPolicy::OnRead` | Server submits `StoreConsumerOffset` during the poll | At-most-once on a steady primary; failover before replication can redeliver | `core/common/src/types/message/poll_options.rs:38-45`, `core/partitions/src/iggy_partition/polls.rs:110-121,284-370` |
| `CommitPolicy::Auto(AutoCommit)` | Interval (default `5s`) and optional event: every message, every n (default `10,000`), or each batch; also on close and revocation | At-least-once across a fresh consumer; crash redelivers uncommitted window | `core/common/src/types/message/poll_options.rs:49-73,122-130` |

Two delivery caveats apply. Under `CommitPolicy::OnRead`, the server does not wait for an fsync
of the stored offset before sending the poll reply (`docs/server/benchmarking.mdx:174`). Under
`CommitPolicy::Auto` with default `CommitAfter::Processing` (as opposed to `Delivery` or
`Marked`), a failing handler stops the consume loop with that message uncounted so a fresh
consumer using `Next` re-reads it; however, calling the loop again on the same consumer
advances past the failure so the next success on that partition commits past it
(`core/sdk/src/consumer_ext/consumer_message_ext.rs:49`; documented on `[master]`, while
`server-0.10.0` omits the note and was not verified at runtime).

**Per-message queue primitives not found:** Running `rg` over
`core/{server,partitions,metadata,binary_protocol,common,sdk}/src` and `docs/` for
`dead.?letter|dlq|\bnack\b|visibility.?timeout|delayed.?message|message.?delay` and
`priority.?queue|per.?message.?ack` found no server-side per-message ack, nack (`nack` appears
only in VSR view-change bitsets), retry queue, dead-letter queue (only a doc comment at
`core/sdk/src/clients/producer_error_callback.rs:62-63` about caller-side storage), delay,
priority, or visibility timeout.

## Publishing, batching, and idempotence

Publishers append batches of immutable messages to one partition per request. Ordering holds
strictly inside each partition and never across partitions. Because timeouts can hide whether a
batch landed, Iggy maintains two bounded server-side retry-deduplication tables while leaving
application-level deduplication to consumers.

Partition ordering is part of Iggy's log model (`docs/introduction/concepts.mdx:22`,
`[released]`). Callers pick a partition through `WirePartitioning`
(`core/binary_protocol/src/primitives/partitioning.rs:27-47`, `[released]`): `Balanced` rotates
round-robin (client-side on binary transports at
`core/common/src/traits/binary_impls/messages.rs:410-412` and server-side on HTTP at
`core/metadata/src/stm/stream/partition_queries.rs:72-93`), `PartitionId` selects one partition
explicitly, and `MessagesKey` hashes with `XxHash32` seed 0 modulo partition count
(`core/common/src/utils/hash.rs:22-24`). Rust callers may also plug in a custom `Partitioner`
(`core/common/src/traits/partitioner.rs:38-51`).

One binary batch layout is reused across `SendMessages`, replicated prepares, on-disk segments,
and poll replies: a 256-byte `BatchHeader` carrying an optional `BatchProducer` tuple
(`producer_id`, `epoch`, wrapping `base_sequence`), followed by 48-byte message headers,
payloads, and optional typed `user_headers` (`core/binary_protocol/src/batch.rs:39-42,91-175`,
`[released]`).

### Message IDs and bounded retry deduplication

Each message carries a 128-bit ID filled with a UUIDv4 via `random_id::get_uuid` when passed as
zero (`core/common/src/utils/random_id.rs:23-25`,
`core/common/src/traits/binary_impls/messages.rs:711`, `core/server/src/http/wire.rs:65`,
`[released]`). **Message-ID deduplication was not found.** The old
`system.message_deduplication` section is rejected at boot as removed
(`core/configs/src/configs_impl/file_provider.rs:289-290,379-381`). Searches for
`message_deduplicator|duplicate_message_id` found no code, and
`docs/sdk/idempotent-producers.mdx:24` warns: "Do not treat a message ID as a deduplication
key".

Instead, the server runs two bounded retry-deduplication tables (`[released]`):

- **Session VSR `ClientTable`:** Deduplicates retries sharing `(client, session, request_id)`
  while the session lives, up to 4,096 clients (`PARTITION_DEDUP_CLIENTS_MAX`,
  `core/partitions/src/iggy_partition/construction.rs:75`). Retries older than the window fail
  with `RequestTooOld`, leaving their outcome unknown
  (`core/common/src/error/iggy_error.rs:307-312`).
- **Per-partition `ProducerTable` (opt-in idempotent producers):** Survives reconnects and new
  sessions (`core/partitions/src/producer_state.rs:35-45`,
  `core/partitions/src/iggy_partition/polls.rs:593-615`). Idempotent batches require an
  explicit `PartitionId`, because `Balanced` or `MessagesKey` fails with
  `ProducerPartitionRequired` (`core/server/src/namespace.rs:150`,
  `core/common/src/error/iggy_error.rs:354-357`). Each partition retains five batches per
  producer across 4,096 producers and expires idle entries after 24 hours.

Documentation warns that a retry outside retained history can append a duplicate
(`docs/sdk/idempotent-producers.mdx:34`). In code, while a producer remains in the table, a
resend older than its five retained batches is refused with `ProducerSequenceOutOfOrder` rather
than appended (`core/partitions/src/producer_state.rs:139-167`). Once evicted by the 24-hour
timeout or 4,096-producer cap, any non-zero sequence is refused with `ProducerUnknown`, and
only sequence zero appends (`core/partitions/src/producer_state.rs:255-276`). Exact duplicates
return the original base offset (or `TransientNotCommitted` while in flight), and older epochs
fail with `ProducerEpochFenced`. The Rust SDK retries up to `RESENDS = 3` times per chunk and
advances to a new epoch at sequence zero on `ProducerUnknown` only when the send was not
uncertain (`core/sdk/src/clients/producer_idempotence.rs:38-138`,
`core/sdk/src/clients/producer.rs:529-543`). A duplicate therefore requires lost producer state
paired with a sequence-zero batch, or the application resending the payload as a fresh batch.

**Key replacement, upsert, or log compaction not found:** Searches across `core/` and `docs/`
for `compact|upsert|supersede|last.?value` found only WAL compaction, poll-buffer compaction,
and geo-topic tombstones. `docs/gateways/kafka.mdx:76` states: "Iggy does not compact records".

## Wire protocols, HTTP surface, and error model

Iggy serves four binary transports (TCP, QUIC, WebSocket, and Linux shared-memory IPC) plus a
shard-0 HTTP JSON API. Binary transports share one consensus-framed wire format, whereas HTTP
has no persistent connection, authenticates each request with a bearer token while keeping a
server-side session, and forwards to primaries in one hop.

### Binary framing and protocol versioning

All four live binary transports — TCP (port 8090), QUIC (8080), WebSocket (8092), and Linux
shared-memory IPC (`[ipc]`, `[master]`) — wrap frames in a fixed 256-byte `#[repr(C)]` header
(`RequestHeader`, `ReplyHeader`, and bodyless `EvictionHeader`;
`core/binary_protocol/src/consensus/header.rs:67,327,707,995`,
`docs/binary-protocol/framing.mdx:6-33`, `[released]`). A separate 16-byte `RequestFrame` and
`ResponseFrame` codec is `[unwired]`: searching with
`rg -n "\bRequestFrame\b|\bResponseFrame\b" . --glob '!core/binary_protocol/src/framing.rs'`
found only its re-export and no callers (`core/binary_protocol/src/framing.rs:39,140`,
`core/binary_protocol/src/lib.rs:97`).

Clients pack a semantic wire version into a 32-bit integer (`major << 20 | minor << 10 |
patch`, `core/binary_protocol/src/version.rs:43-46`, `[released]`). On master, bit 30
(`ROUTES_BY_EPOCH`) advertises epoch-aware partition routing
(`core/binary_protocol/src/version.rs:111`, `[master]`; bit 30 was reserved zero in
`server-0.10.0`). `server-0.10.0` accepted only protocol `0.12.2` with replica wire revision
`1`, whereas the pin accepts `0.12.3` through `0.12.7`, sets `REPLICA_WIRE_REVISION` to `32`,
and adds new commands including `GetPartitionEpochRoute` and `GetIpcKey`
(`core/binary_protocol/src/version.rs:137,335,365`, `core/binary_protocol/src/codes.rs:170-195`,
`[master]`). Login puts `ClientVersionInfo` ahead of credentials so incompatible clients are
evicted with `IncompatibleProtocol` and the accepted range
(`core/binary_protocol/src/consensus/header.rs:983,1019-1022,1112`, `[released]`). Retired
command codes are never reused; a unit test locks 12 retired numbers in `RETIRED_CODES`
(`core/binary_protocol/src/codes.rs:21,208-212`).

### Error model and size limits

Server and SDK errors share `#[repr(u32)] enum IggyError`, whose retired gaps stay reserved so
native foreign SDKs can match integer codes directly
(`core/common/src/error/iggy_error.rs:26-44`, `[released]`). `IggyError` itself has no
`is_retryable` predicate (`core/common/src/error/iggy_error.rs:1405-1457`). Retryability is
instead decided by the SDK driver (`core/sdk/src/driver.rs:1623-1734`) and HTTP mapping in
`render_iggy_error` (`core/server/src/http/error.rs:88-178`):

- `TransientNotAccepted` (58, HTTP `503` with `Retry-After`): rejected before admission, safe to
  retry anywhere `[released]` (`core/common/src/error/iggy_error.rs:220-224`,
  `core/server/src/http/error.rs:161-175`).
- `TransientNotCommitted` (57, HTTP `504`): outcome unknown; binary clients replay the same
  request ID, whereas HTTP mints a new ID per call so retrying can apply a write twice
  `[released]` (`core/common/src/error/iggy_error.rs:215-219`,
  `core/server/src/http/error.rs:148-153`).
- `NotPrimary` (89, HTTP `503`), `DeferredPollCapacityExceeded` (90, HTTP `503`), and
  `LifecycleBusy` (88): signal route refreshes or backoff `[released]`
  (`core/common/src/error/iggy_error.rs:324-334`).
- `FreeSpaceReserveReached` (4109, HTTP `507` with `Retry-After`): data disk hit its reserve so
  nothing was admitted `[master]` (`core/common/src/error/iggy_error.rs:980-987`,
  `core/server/src/http/error.rs:158-174`).
- HTTP errors serialize as JSON `ErrorResponse` (`id`, `code`, `reason`, optional `field`),
  mapping unenumerated variants to HTTP `400` `[released]`
  (`core/server/src/http/error.rs:49-60,164`).

`message_bus.max_message_size` defaults to `64 MiB` (`256 MiB` ceiling) and
`http.max_request_size` defaults to `2 MB` (`256 MiB` ceiling; `core/server/config.toml:63,1540`,
`core/configs/src/server_config/message_bus.rs:235-238`, `[released]`). On shard 0, HTTP
partition writes cap concurrency at 32 per session (`429`) and 128 globally (`503`), including
detached `?ack=none` writes; the global cap bounds how far HTTP work can delay consensus
(`core/server/src/http/admission.rs:34-49,71-86`, `[released]`). Relayed partition requests
separately cap hop targets at 128 node-wide and 32 per credential
(`core/server/src/http/admission.rs:95,100`, `[released]`).

### Binary versus HTTP capabilities

| Capability | Binary transports | HTTP REST (`core/server/src/http.rs:474-513`) | Status & citations |
| --- | --- | --- | --- |
| Consumer-group polling | Join, leave, sync, group polls | Refused; SDK returns `FeatureUnavailable` | `[released]` `core/server/src/http/handlers.rs:1448-1451`, `core/sdk/src/http/consumer_groups.rs:130-145` |
| Multi-partition fetch | `FetchMessages`, `CancelDeferredRequest` | Not exposed | `[released]` `core/binary_protocol/src/codes.rs:112-114` |
| Sessions and routes | `BindSession`, route queries (`GetPartitionEpochRoute`, `GetIpcKey` `[master]`) | Bearer tokens with server-side sessions (`metadata.clients_table_max`); one-hop forwarding | `[released]` / `[master]` `core/binary_protocol/src/codes.rs:41`, `docs/server/configuration.mdx:124-126` |
| Committing long poll | Single command with `auto_commit` | `GET` refuses `auto_commit=true` (`400 CommittingGet`); `POST` commits | `[released]` `core/server/src/http/handlers.rs:1392-1442`, `core/server/src/http/error.rs:652-660` |
| Produce and read flags | Topic durability options | `?ack=replicated` (`201`) or `none` (`202`); `?consistency` (`307` or `503`) | `[released]` `core/server/src/http/handlers.rs:2013-2045`, `core/server/src/http/error.rs:621-670` |
| Health, metrics, UI | `PING`, `GET_STATS` | `/ping`, `/stats`, `/metrics`, `/users/refresh-token`, `/ui`; `/ready`, node metrics, `core/server/openapi.json:2-5` `[master]` | `[released]` / `[master]` `core/binary_protocol/src/codes.rs:30-32`, `core/server/src/http.rs:375-512` |

## Rust SDK resilience, flow control, and foreign SDK parity

The Rust SDK assumes a replicated cluster where primaries move and sockets drop. Binary clients
pool replica links under one retained session, retry safe refusals up to a deadline, and pause
a partition's read lane whenever a server-committing poll ends with an uncertain outcome.

### Reconnection, timeouts, and retries

Binary clients share `ReplicaLinks` and `Driver` (`core/sdk/src/links/replicas.rs:173`,
`core/sdk/src/driver.rs:256-650`, `[released]`). `ReplicaLinks` keeps one link per replica,
rebinds new sockets to the session via `BindSession` (10-second timeout), caps parallel dials
at four, and backs off reconnects with full jitter up to 10 seconds
(`core/sdk/src/links/replicas.rs:69-92,137,1512`). On Linux with the `ipc` feature (`[master]`),
local links upgrade to shared memory and fall back permanently to TCP after three consecutive
closes (`core/sdk/src/links/replicas.rs:83,1738-1763`). Client heartbeats default to 5 seconds
across TCP, HTTP, QUIC, and WebSocket
(`core/common/src/types/configuration/tcp_config/tcp_client_config.rs:70`,
`core/common/src/types/configuration/http_config/http_client_config.rs:43`,
`core/common/src/types/configuration/quic_config/quic_client_config.rs:74`,
`core/common/src/types/configuration/websocket_config/websocket_client_config_builder.rs:28`).

Binary operations default to a 30-second deadline with jittered retry pauses up to 1 second
(`core/common/src/traits/binary_transport.rs:44`, `core/sdk/src/links/mod.rs:64-69,281-302`). In
`Driver::settle`, the SDK retries `TransientNotAccepted`, lost links,
`DeferredPollCapacityExceeded` `[released]`, and `FreeSpaceReserveReached` `[master]` until the
deadline (`core/sdk/src/driver.rs:1623-1734`). Two retries are conditional: `NotPrimary`
refreshes routes and retries on normal calls, but fails immediately on a pinned replica or
multi-partition fetch; `LifecycleBusy` retries with a fresh request ID only when the outcome is
not uncertain (`core/sdk/src/driver.rs:1664-1696`).

If a `CommitPolicy::OnRead` poll loses its reply in flight, the server may still have moved the
offset. The SDK returns `FetchProgressUncertain`, holds a slot in its pending-operations pool
(default 256 operations and 64 MiB), and blocks further reads on that partition until a late
reply settles it or the caller invokes `abandon_operation`
(`core/common/src/types/configuration/pending_operations_config.rs:38-40`,
`core/sdk/src/clients/client.rs:113-120`, `core/sdk/src/driver.rs:321-325,1638-1647`,
`[released]`). On HTTP, `HttpClient` wraps
`reqwest` with exponential backoff, retries `LifecycleBusy` within 30 seconds, and maintains
`progress_blocks` for uncertain `auto_commit` polls
(`core/sdk/src/http/http_client.rs:121-125,154-169`, `[released]`). Master adds
`FreeSpaceReserveReached` retries and `WriteState` tracking (`Unsent`, `InFlight`, `Committed`,
`Cancelled`) so a deadline firing after a `201` reply still succeeds
(`core/sdk/src/http/http_client.rs:55-96`, `[master]`).

### Background batching and consumer flow control

`IggyProducer` offers asynchronous batching via `ProducerDispatcher` and `BackgroundConfig`
(`core/sdk/src/clients/producer_config.rs:34,60-76,125`,
`core/sdk/src/clients/producer_dispatcher.rs:39-155`, `[released]`). By default it runs one
ordered shard, flushes at `1 MiB`, 1,000 sends, or `1 ms` linger, and caps queued plus
in-flight bytes at `32 MiB`. Global `max_in_flight` defaults to zero (no bound across
partitions, while `OrderedSharding` serializes writes per partition;
`core/sdk/src/clients/producer_config.rs:67-76`). When full, `BackpressureMode::Block` waits by
default, while `BlockWithTimeout` or `FailImmediately` errors; failed background batches go to
`ErrorCallback` (default `LogErrorCallback` logs and drops them,
`core/sdk/src/clients/producer_error_callback.rs:207-225`). `PartitionReader` bounds consumer
prefetching via `FetchCapacity` permits, switches to demand-gated reads under `OnRead`, and
reports skipped offsets in `ReadError::lost` (`core/sdk/src/clients/reader.rs:105,207-243`,
`[released]`).

### Foreign SDK parity

The eight SDKs under `foreign/` use two strategies (`docs/sdk/introduction.mdx:8-22`). Python
(`pyo3`), C++ (`cxx`), and PHP (`ext-php-rs`) wrap `core/sdk` over FFI and inherit all four
transports (`foreign/python/Cargo.toml:41,43`, `foreign/cpp/Cargo.toml:33,35`,
`foreign/php/Cargo.toml:34,36`). Java, C#, Go, Node.js, and Swift implement the wire protocol
natively; no cross-language wire code generation from Rust was found (searched `foreign/` and
`core/binary_protocol/` for IDL schemas or generators). Native parity relies on protocol docs
under `docs/binary-protocol/`, hand-maintained error tables, and the CI `iggy-conformance`
suite (`foreign/go/errors/generator/main.go:46`, `core/common/src/error/iggy_error.rs:27-29`,
`.github/workflows/_test_conformance.yml:42-80`). Native unit tests also compare against
Rust-generated JSON fixtures and golden wire vectors (`foreign/swift/README.md:684-687`,
`foreign/go/internal/command/message_test.go:98-105`,
`foreign/node/src/wire/message/message-batch.test.ts:43-48`). Even so, native SDKs lag Rust in
transports, connection-string options, and uncertain-operation recovery
(`docs/sdk/introduction.mdx:22,55,152`).

## Deferred polling and waiting for messages

When a partition is caught up, tight polling wastes CPU and round trips. Iggy uses server-side
deferred long polling: a consumer sends a wait deadline and minimum count, and the server parks
the request until data commits or time runs out.

**Server push streams were not found** in `core/binary_protocol/src/codes.rs` or
`core/server/src/`. Binary clients wait through `PollMessagesDeferred` or multi-partition
`FetchMessages` (`core/server/src/dispatch/fetch.rs:18-20,125-241`, `[released]`). Each shard
parks `Waiter` and `ReadinessWaiter` entries until a commit marks `Signals`, while cross-shard
`FetchMessages` watches local `Mirror` snapshots fed by owner-shard `Watch` pushes
(`core/shard/src/poll/deferred.rs:328-351,499-558,667-757`, `[released]`).

Three safeguards cover edge cases. `CommitGate` uses atomic `SeqCst` compare-and-swap so
`CancelDeferredRequest` cannot race an `OnRead` offset commit
(`core/shard/src/poll/deferred.rs:238-273`, `[released]`). `OversizedTurn` lets a single first
record larger than `max_bytes` return alone instead of stalling forever
(`core/shard/src/poll/deferred.rs:220-236`, `[released]`). On master, `ChainFrom` and
`ChainAfter` keep quiet partitions from blocking ready partitions in pipelined `FetchMessages`
(`core/server/src/dispatch/fetch.rs:109-116,271-350`, `[master]`).

Deferred polling is bounded on server (`core/server/config.toml:997-1018`,
`core/configs/src/server_config/sharding.rs:73-155,352-382`, `[released]`) and client
(`core/sdk/src/driver.rs:78-79,515-517`, `[released]`):

| Parameter | Default | Consequence when limit is reached |
| --- | --- | --- |
| `sharding.deferred_poll_max_wait` | `"30 s"` | Server clamps longer waits (wire ceiling `600 s`) |
| `sharding.deferred_poll_max_pending` | `1024` | Excess waits fail with `DeferredPollCapacityExceeded` without moving offsets |
| `sharding.deferred_poll_max_pending_per_session` | `64` | Busy session or HTTP user hits `DeferredPollCapacityExceeded` first |
| `sharding.deferred_poll_max_read_bytes` | `"16 MiB"` | Caps memory reserved for one deferred read |
| `sharding.deferred_poll_max_inflight_bytes` | `"64 MiB"` | Extra reads wait for earlier reads to finish (ceiling `1 GiB`) |
| SDK `MAX_DEFERRED_REQUESTS` and per-consumer cap | `64` and `32` | Extra client waits pause for a local lease within their deadline |

Over HTTP, non-committing long polls use `GET` on `/messages/deferred`. Passing
`auto_commit=true` on `GET` fails with `400 CommittingGet`, whereas `POST` on the same route
commits, because an offset change must not ride on a `GET` that proxies may resend
(`core/server/src/http/handlers.rs:1392-1442`, `core/server/src/http/error.rs:652-660`,
`[released]`).

## Authentication, authorization, TLS, and secrets

Every broker command requires authentication except health probes, login and token refresh
routes, CORS preflight, and embedded web UI assets. Iggy layers local passwords, personal
access tokens, HTTP JWTs, federated JWKS issuers, and optional external auth callouts
underneath three-level permissions, TLS on network transports, and optional per-stream at-rest
encryption.

Unauthenticated access is limited to `PING`, HTTP `/ready` (`[master]`), login and refresh
routes, CORS preflight, and `/ui` assets (`docs/server/security.mdx:51`,
`core/server/src/http.rs:474-512`).

### Authentication and session revocation

- **Passwords and root bootstrap** `[released]`: The primary hashes passwords with Argon2 PHC
  before consensus so plaintext never enters the WAL
  (`core/server/src/users.rs:20-37,92-97,207-235`). On a fresh data directory, a solo node
  fails startup without `IGGY_ROOT_USERNAME` and `IGGY_ROOT_PASSWORD` (unless dev-only
  `--with-default-root-credentials` sets `iggy` and `iggy`), whereas a cluster replica waits
  and logs warnings so another replica can initialize root
  (`core/server/src/boot/credentials.rs:64-66,111-132,195-223`,
  `core/server/src/args.rs:151-164`).
- **Personal Access Tokens** `[released]`: Only the 64-byte hex BLAKE3 hash replicates
  (`core/server/src/pat.rs:83-132`). Users default to 100 tokens with an enabled expiry cleaner
  (`core/server/config.toml:344,351`, `core/server/src/boot/mod.rs:2045-2055`).
- **HTTP JWT and JWKS** `[released]`: Self-issued HS256 tokens default to 1-hour expiry
  (`core/server/src/http/jwt.rs:123-242`). Omitting JWT secrets on a solo node mints an
  ephemeral key each start (invalidating tokens across restarts and disabling follower HTTP
  forwarding); enabling `cluster.auth` derives a shared key from the cluster secret via BLAKE3
  (`core/server/src/http/jwt.rs:54-67,109-124`). Opt-in `[[http.jwt.trusted_issuers]]` verifies
  external RSA or EC tokens via cached JWKS refreshes rate-limited to one per 10 seconds per
  issuer and maps them onto a non-root user (`core/server/src/http/jwks.rs:42,115-120`,
  `core/server/src/http/jwt.rs:139-165,257-280`).
- **Active session revocation** `[master]`: Master adds `access_revision` and `token_id` to
  `JwtClaims` so password changes, PAT removals or expiries, and user deactivation immediately
  revoke active sessions and existing JWTs (`core/server/src/http/jwt.rs:27-33,227-229`,
  `docs/server/security.mdx:25-49`).
- **External auth callout** `[released]` (PAT support `[master]`): `[external_auth]` (default
  off) delegates unknown logins to an HTTP service capped at 64 callouts per thread via
  `CalloutGuard`; master adds `credential_types` for PAT callouts
  (`core/server/src/external_auth.rs:18-63,168-205`).

### Authorization, TLS, encryption at rest, and secret handling

`Permissioner` evaluates cascading global, stream, and topic permissions; root bypasses all
checks and cannot be deleted or edited (`core/metadata/src/permissioner/mod.rs:26-158`,
`core/common/src/error/iggy_error.rs:180-185`, `[released]`). On master, stream and topic
listings filter results to readable resources rather than rejecting callers lacking global list
permission (`core/metadata/src/permissioner/mod.rs:50-139`, `docs/server/security.mdx:90`,
`[master]`).

| Surface | Config section | Behavior and defaults | Status & citations |
| --- | --- | --- | --- |
| TCP and WebSocket TLS | `[tcp.tls]`, `[websocket.tls]` | Default off; `self_signed = true` mints loopback cert only if `cert_file` is missing | `[released]` `core/server/src/boot/credentials.rs:517,563,615-621` |
| TCP mutual TLS | `[tcp.tls.client_auth]` | `disabled`, `optional`, or `required` with `ca_file`; no user mapping or CRL/OCSP | `[master]` `core/configs/src/server_config/tcp.rs:55-86`, `docs/server/security.mdx:128-155` |
| QUIC TLS | `[quic.certificate]` | Mandatory; `self_signed = true` always mints ephemeral cert and ignores PEM files | `[released]` `core/server/src/boot/credentials.rs:579-585,628-643` |
| HTTP TLS | `[http.tls]` | Default off; PEM files only; negotiates HTTP/2 and HTTP/1.1 | `[released]` `core/server/src/http/tls.rs:68-69,87-98,143-170` |
| Cluster security | `[cluster.auth]`, `[cluster.tls]` | Optional PSK handshake and TLS 1.3 (TLS requires `cluster.auth.enabled = true`) | `[released]` `core/configs/src/server_config/cluster.rs:1602-1617` |
| Encryption at rest | `[encryption]` | Default off; per-stream AES-256-GCM-SIV key wrapped under server key; payloads and headers only | `[released]` `core/server/src/stream_keys.rs:44-167`, `docs/server/security.mdx:157-170` |

Setting `[tcp.tls.client_auth]` to `required` breaks the Rust SDK, Kafka gateway,
`iggy-upgrade`, and direct geo links because the Rust SDK cannot yet present client
certificates, and client certificates apply to the TCP listener only
(`docs/server/security.mdx:143-147,155`). The Linux shared-memory IPC link uses no TLS and
serves only same-host clients under the same OS user (`docs/server/configuration.mdx:297-303`,
`[master]`).

Secret fields carry `#[serde(skip_serializing)]` so they stay out of `current_config.toml`
(`core/configs/src/common/http.rs:134-146`, `core/configs/src/common/system.rs:95-104`,
`core/server/src/config_writer.rs:108`, `[released]`). Environment secrets log as `******` via
`#[config_env(secret)]` (`core/configs/src/configs_impl/typed_env_provider.rs:29,189-206`).
`Display` renders `[redacted]` (`core/configs/src/server_config/displays.rs:211`). Client
stream keys zeroize immediately after wrapping (`core/server/src/stream_keys.rs:89-97`).

## Configuration loading, validation, and reload

The server loads its configuration once at startup from embedded defaults, an optional TOML
file, and environment variables, then validates cross-section rules before opening listeners.
There is no live configuration reload, so changing settings requires restarting the process.

`FileConfigProvider` merges three Figment layers in ascending precedence
(`core/configs/src/configs_impl/file_provider.rs:225-282`, `[released]`). Layer 1 compiles in
`core/server/config.toml` (`core/configs/src/server_config/server.rs:336`). Layer 2 loads an
optional TOML file at `IGGY_CONFIG_PATH` or an upward-searched `core/server/config.toml`,
warning and falling back to defaults if absent
(`core/configs/src/configs_impl/file_provider.rs:244-257,339-362`). Layer 3 applies `IGGY_`
environment variables after an optional `.env` or `IGGY_ENV_PATH` read where existing process
variables win (`core/server/src/main.rs:199-206`). `#[derive(ConfigEnv)]` generates flat names
listable via `--list-config-env-vars`, and array environment overrides replace entire TOML
arrays (`core/configs_derive/src/config_env.rs:35,118-148`,
`docs/server/configuration.mdx:62`).

CLI flags control lifecycle rather than tuning: `--fresh`, `--replica-id`,
`--with-default-root-credentials`, and `--list-config-env-vars` are `[released]`
(`core/server/src/args.rs:103-172`). Master adds `--lost-voter`, `--storage-preflight`, and
`--build-identity` (`core/server/src/args.rs:122-135,173-185`, `[master]`). Startup validation
(`ServerConfig::validate_formation`, named `validate` in `server-0.10.0`) checks cross-section
bounds before binding (`core/configs/src/server_config/validators.rs:52-91`, `[released]`).
After sockets bind, `write_current_config` persists non-secret effective settings and bound
ports to `{path}/runtime/current_config.toml` (`core/server/src/config_writer.rs:65-137`,
`[released]`).

### Unknown keys, obsolete keys, and docs-vs-code divergence

- **Strict TOML tables:** `ServerConfig`, `cluster`, and `node` set
  `#[serde(deny_unknown_fields)]` `[released]` (`core/configs/src/server_config/server.rs:182`,
  `core/configs/src/server_config/cluster.rs:285`,
  `core/configs/src/server_config/node.rs:32`). So do `[master]` tables `tiered_storage`,
  `geo`, `geo_link`, `ipc`, and `tcp.tls.client_auth`
  (`core/configs/src/server_config/tiered_storage.rs:243`,
  `core/configs/src/server_config/geo.rs:74`, `core/configs/src/server_config/geo_link.rs:58`,
  `core/configs/src/server_config/ipc.rs:36`, `core/configs/src/server_config/tcp.rs:80`).
- **Permissive older nested tables:** Read from their serde attributes, `HttpConfig`,
  `TcpConfig`, `HeartbeatConfig`, `ConsumerGroupConfig`, and `LoggingConfig` omit
  `deny_unknown_fields` and ignore unknown TOML keys (`core/configs/src/common/http.rs:62`,
  `core/configs/src/server_config/tcp.rs:26`, `core/configs/src/common/server.rs:98,132`,
  `core/configs/src/common/system.rs:39`, `docs/server/configuration.mdx:63`).
- **Obsolete keys halt boot:** Keys in `RELOCATED_CONFIG_KEYS` (such as `system`, `stream`,
  `topic`, `extra`, and `consumer_group.session_timeout`) always reject startup in TOML and env
  form (`core/configs/src/server_config/server.rs:108-173`,
  `core/configs/src/configs_impl/file_provider.rs:178-213`, `[released]`).
- **Docs-vs-code contradiction on unknown `IGGY_` env vars:** `docs/server/configuration.mdx:63`
  claims unknown `IGGY_` names "reject startup". In code, `check_unknown_env_names` rejects
  them only in `cfg!(debug_assertions)` builds and logs a stderr warning while booting in
  release builds (`core/configs/src/configs_impl/file_provider.rs:148-176`, `[released]`).

**Runtime configuration reload not found:** Searching `core/server/src/`, `core/configs/src/`,
and `docs/server/configuration.mdx` for `SIGHUP|hot.?reload|reload_config|config.*reload|notify::`
and `FileWatcher` found only WAL reload budgets and startup-only `tracing_subscriber::reload`
in `Logging::late_init` (`core/server_common/src/log/logger.rs:193-262`).

## Observability and health endpoints

Iggy exposes HTTP liveness and readiness endpoints, an authenticated Prometheus scrape route
carrying node and per-shard series, structured `tracing` logs, and cgroup-aware process stats.
OpenTelemetry exporters compile into the server, but Iggy documents server OTLP export as
unavailable and tells operators to leave telemetry disabled. The cause was not verified.

### Health endpoints and Prometheus metrics

Unauthenticated `GET /ping` returns `"pong"` (`core/server/src/http.rs:375,476`,
`core/server/src/http/handlers.rs:219-221`, `[released]`). On master, unauthenticated
`GET /ready` returns `200 OK` once `shard.metadata_ready()` holds and `503` beforehand
(`core/server/src/http.rs:376,477`, `core/server/src/http/handlers.rs:223-229`, `[master]`).
Optional `systemd` `sd_notify` hooks sit behind the `systemd` feature
(`core/server/src/boot/systemd.rs:28-79`, `[released]`).

Prometheus metrics mount at `http.metrics.endpoint` (default `"/metrics"`) when `http.enabled`
and `http.metrics.enabled` are true (both default `true`,
`core/server/src/http.rs:426-433,506-511`, `[released]`). Scrapes require a JWT or PAT bearer
token (`core/server/src/http/handlers.rs:754-775`). Any authenticated user sees unprefixed node
totals and per-shard `ShardMetrics` (`core/shard/src/metrics.rs:18-38`,
`docs/server/monitoring.mdx:46-135`, `[released]`). Collectors on `stats_registry` require
`read_servers` or `manage_servers`: per-topic `TopicUsage` gauges ship in the release
`[released]` (`core/server/src/http/metrics.rs:142-218,437-443`,
`core/server/src/http/handlers.rs:767-776`). Master adds `DiskUsageMetrics`,
`DataDiskFreeSpace`, `LongTermLags`, and `http.metrics.topic_gauges` (default `true`) on that
gated path, plus `GET /cluster/nodes/{replica_id}/metrics` to relay scrapes across peers
(`core/server/src/http/metrics.rs:87-138,320,437-443`, `core/server/config.toml:201`,
`core/server/src/http/node_metrics.rs:32-47`, `[master]`). Disabling HTTP disables Prometheus
scraping altogether (`core/server/src/http/metrics.rs:62-66`). `GET /stats` returns Linux
cpuset and cgroup-aware process stats via `SystemProbe::capture`
(`core/system_stats/src/lib.rs:46-150`, `[released]`).

### Logging, OpenTelemetry, and trace propagation

`Logging` buffers early boot records in `early_init` and attaches stdout, rotated files, and
`RUST_LOG` or `logging.level` filters in `late_init`
(`core/server_common/src/log/logger.rs:180-548`, `core/server/src/boot/mod.rs:301`,
`[released]`). `init_telemetry` wires Tonic gRPC and `CompioRuntime` HTTP OTLP exporters behind
`telemetry.enabled` (default `false`, `core/server_common/src/log/logger.rs:440-548`,
`core/server_common/src/log/runtime.rs:24-40`, `[released]`). However, pin docs state that
server OTLP export is unavailable: "`grpc` prevents startup, and `http` does not deliver logs
or traces. Leave `enabled = false`" (`docs/server/configuration.mdx:384`,
`docs/server/monitoring.mdx:174`, `[documented]`; `server-0.10.0` had no `docs/` directory, so
release OTLP behavior is not verified). Neither doc states a cause, and the root cause of the
HTTP and gRPC OTLP failures was not verified.

**Message-level trace-context propagation not found:** Although
`core/server_common/src/log/logger.rs:526` registers `TraceContextPropagator`, a repo-wide
`git grep -i -E 'traceparent|tracestate'` at the pin returned zero matches (including
`gateways/kafka/`), and searching `core/` for
`TextMap|inject.*header|extract.*header|user_headers.*trace` found no HTTP header extraction or
message `user_headers` trace propagation.

## Benchmarking

Iggy ships its own Rust load generator (`iggy-bench`), report builder, and web dashboard in the
same workspace to compare workloads across transports and commits. `iggy-bench` drives an
already-running server across eight producer, consumer, consumer-group, and end-to-end
workloads.

`iggy-bench` supports TCP (plus Linux `--ipc` `[master]`), QUIC, HTTP, and WebSocket across
eight workloads (`docs/server/benchmarking.mdx:48-132`, `[released]`). `BenchmarkReportBuilder`
writes JSON reports and charts with decimal `MB/s`, per-actor percentiles, pooled latency
histograms, and time series for `core/bench/dashboard/`
(`core/bench/src/analytics/report_builder.rs:52-160`,
`core/bench/src/analytics/metrics/latency_distribution.rs:34-51`, `[released]`). End-to-end
workloads compute latency as current wall clock minus the first message's `origin_timestamp`
(`core/bench/src/actors/consumer/client/low_level.rs:141-146`).

**Coordinated omission and pacing:** The phrase "coordinated omission" was **not found** in
`core/bench/` or `docs/` (searched `coordinated.?omission`). Elsewhere in `docs/`, `open.?loop`
matches an open-loop 4,000 req/s TCP run in the Linux tuning guide
(`docs/server/linux-tuning.mdx:130`). The word `omission` appears once in an unrelated config
note (`docs/server/configuration.mdx:410`). Inside `iggy-bench`, actors run a **closed loop**:
`produce_batch` times `send_messages`, records `batch.latency`, and only afterwards awaits
`BenchmarkRateLimiter::wait_until_necessary`
(`core/bench/src/actors/producer/client/low_level.rs:76-85`,
`core/bench/src/actors/producer/benchmark_producer.rs:121-135`, `[released]`). The limiter caps
catch-up burst credit to 100 ms (`BURST_WINDOW_MILLIS`), with random `start_phase` staggering
on `[master]`, so stalls lower throughput rather than inflating latency with scheduled wait
time (`core/bench/src/utils/rate_limiter.rs:32-55`). On `[master]`, the dashboard refuses
latency comparisons on uncapped runs and badges rate-limited runs that miss targets or finish
unevenly (`core/bench/dashboard/frontend/src/pages/methodology.rs:276-278,417-480`,
`core/bench/dashboard/shared/src/delta.rs:107`,
`core/bench/dashboard/shared/src/metrics.rs:171-180,401`).

Iggy's own measurements (attributed to Iggy, not verified here): on AWS `i4i.4xlarge` running
`0.9.0` builds (September to November 2026), reruns moved throughput by up to 1.4 percent
"apart from runs with a badge", rate-limited P50 by up to 1.9 times, P90 to P99 by up to 1.6
times, and P99.9 by up to 5.4 times
(`core/bench/dashboard/frontend/src/pages/methodology.rs:346-351`). Enabling transparent huge
pages raised P99.9 roughly 10 times (`docs/server/benchmarking.mdx:160`). An untrimmed SSD lost
about one-fifth of throughput over three passes (`docs/server/benchmarking.mdx:162`).

## Adjacent components: CLI, gateways, web UI, MCP, and connectors

Several companion tools live alongside `iggy-server` in the repository. Each connects over
standard binary or HTTP APIs rather than sharing server memory.

- **`core/cli`** `[released]`: Clap CLI (`iggy-cli`) wrapping `core/sdk` for streams, topics,
  partitions, messages, consumer groups, offsets, users, PATs, clusters, and connectors
  (`core/cli/Cargo.toml:20-21`, `core/cli/src/main.rs:25-120`).
- **`core/kafka_wire`, `gateways/kafka`, and `docs/gateways/kafka.mdx`** `[released]` with
  `[master]` additions: Separate `iggy-gateway-kafka` process bridging Kafka clients via
  `core/sdk` with `ExternalGroup` offsets and no compaction or transactions
  (`gateways/kafka/Cargo.toml:20-22`, `docs/gateways/kafka.mdx:6-102`); `__consumer_offsets`
  mirroring (`IGGY_KAFKA_CONSUMER_OFFSETS_TOPIC`) and `DescribeLogDirs` are `[master]`
  additions after gateway `0.2.0` (`docs/gateways/kafka.mdx:86-90`).
- **`core/web_ui`** `[master]`: Dioxus WebAssembly SPA replacing `0.10.0`'s `web/` app,
  embedded at `/ui` under `--features iggy-web` and `http.web_ui = true`
  (`core/web_ui/README.md:1-30`, `core/server/src/http/web.rs:40-64`).
- **`core/ai/mcp`** `[released]`: Separate `iggy-mcp` server exposing Iggy over MCP (HTTP or
  stdio) via TCP (`core/ai/mcp/README.md:1-35`).
- **`core/connectors`** `[master]`: Four-line redirect to `apache/iggy-connectors`
  (`core/connectors/README.md:1-4`).
- **`helm/charts/iggy`** `[released]` with `[master]` updates: Kubernetes chart for Deployment
  or StatefulSet clusters with Secrets, `/ping` and `/ready` probes, and authenticated
  `ServiceMonitor` scrapes (`helm/charts/iggy/values.yaml:19-225`,
  `helm/charts/iggy/templates/deployment.yaml:341-356`).

## How this differs from pachinko today

Iggy is a partitioned append-only log built around exclusive consumer-group partition ownership
and offset cursors. Pachinko is a single-queue service of dynamic pockets where higher-ranked
records supersede older ones in place and consumers acknowledge individual records under timed
pocket leases.

| Topic | Iggy | pachinko |
| --- | --- | --- |
| Storage hierarchy | Stream, topic, numbered partitions; immutable log (`docs/introduction/concepts.mdx:22-48`) | Single queue of flat `pocket_key` pockets with keyed, ranked records (`pachinko:docs/specs/pachinko.allium:6-10,176-246`) |
| Key updates | None; no compaction (`docs/gateways/kafka.mdx:76`) | Higher `rank` supersedes in place; equal returns `409`; lower is `stale` (`pachinko:docs/reference/http-api.md:28,73-77`) |
| Consumer identity | Explicit join, leave, sync with sticky-fair assignment (`core/metadata/src/stm/consumer_group.rs:191-271`) | No joining; callers send any `consumer_id`, shared IDs share one lease (`pachinko:docs/decisions/0027-no-joining.md:56-68,173-175`) |
| Exclusivity and fencing | Two-phase revocation plus generation in `PartitionContext` (`core/partitions/src/iggy_partition/construction.rs:538-572`, `core/binary_protocol/src/primitives/partition_history.rs:24-38`) | Exclusive pocket lease with UUIDv7 `lease_id`; ended leases return `409 lease_not_active` (`pachinko:docs/reference/http-api.md:102-105`, `pachinko:docs/specs/pachinko.allium:159-163`) |
| Liveness and expiry | Heartbeat eviction, 36s lease, 30s drain timeout; no max poll interval (`core/configs/src/common/server.rs:98-143`, `core/server/config.toml:24,384`) | 5m `--lease-ttl-ms` extended on pull, ack, nack, renew; 1s sweep; 3 lapses park pocket (`pachinko:docs/reference/configuration.md:49-50,60`, `pachinko:docs/reference/http-api.md:149-165`) |
| Progress and dead letters | Per-consumer or group offset per partition (`Manual`, `OnRead`, `Auto`); no per-message ack, nack, or DLQ (`core/common/src/types/message/poll_options.rs:34-87`) | Per-record `ack` and `nack` reconciled on lease end; nacks enter `DeadLetter` (`12h`) (`pachinko:docs/specs/pachinko.allium:76-77,245-275,922-1071`) |
| Publish idempotence | Session `ClientTable` plus per-partition `ProducerTable` (5 batches, 4,096 producers, 24h idle; `core/partitions/src/producer_state.rs:35-45`) | Rank monotonicity per `(pocket_key, record_key)` (`pachinko:docs/reference/http-api.md:28`) |
| Protocols and waiting | Three network binary transports `[released]`, Linux IPC `[master]`, HTTP REST; deferred polling (`core/binary_protocol/src/consensus/header.rs:67`, `core/shard/src/poll/deferred.rs:296-305`) | HTTP JSON only (10 routes); immediate `pull` returns `no_pocket` when empty (`pachinko:docs/reference/http-api.md:28-37,47-50`) |
| Security and TLS | Passwords, PATs, JWT, JWKS, external auth, RBAC, network TLS, TCP mTLS `[master]`, per-stream AES-256-GCM-SIV (`docs/server/security.mdx:8-199`) | No auth, TLS, or secrets; loopback bind default (`pachinko:docs/reference/http-api.md:20`, `pachinko:docs/explanation/security-model.md:36-41`) |
| Configuration | Embedded TOML, file, `dotenvy`, and `IGGY_*` env via Figment (`core/configs/src/configs_impl/file_provider.rs:148-263`) | CLI flags only; no file or env vars (`RUST_LOG` ignored); unknown flags exit 1 (`pachinko:docs/reference/configuration.md:11-36,64-75`) |
| Observability | `/ping`, `/ready` `[master]`, auth `/metrics`, node metrics `[master]`, `tracing`; OTLP unavailable (`core/server/src/http/handlers.rs:219-229,754-822`, `docs/server/configuration.mdx:384`) | `GET /healthz`, `GET /readyz`, stderr `tracing` via `--log-level`; no `/metrics` (`pachinko:docs/reference/http-api.md:36-37`, `pachinko:docs/reference/configuration.md:57`) |
| Benchmarking | `iggy-bench` (8 workloads, 4 transports, rate limiter, JSON, dashboard; `core/bench/src/actors/producer/benchmark_producer.rs:121-135`) | `pachinko-loadgen` (4 throughput workloads plus `lapse` probe; fail-closed stdout stats; `pachinko:loadgen/src/main.rs:24-32`, `pachinko:loadgen/src/report.rs:19-65`) |

## Limits Iggy records itself

Apache Iggy documents several non-guarantees and unfinished edges in its handbook and source
comments. Each item below comes directly from Iggy's own repository.

- **Unavailable server OTLP export:** gRPC halts startup and HTTP delivers nothing, so
  operators must leave `telemetry.enabled = false` (`docs/server/configuration.mdx:384`,
  `docs/server/monitoring.mdx:174`).
- **TCP mutual TLS incompatibilities:** Requiring client certs breaks the Rust SDK, Kafka
  gateway, `iggy-upgrade`, and direct geo links, with no CRL, OCSP, or user mapping
  (`docs/server/security.mdx:143-155`).
- **HTTP-coupled unprefixed metrics:** Disabling HTTP disables Prometheus scraping, and metric
  names omit an `iggy_` prefix (`core/server/src/http/metrics.rs:62-66`,
  `docs/server/monitoring.mdx:54`).
- **Bounded idempotence history:** Each partition keeps five batches for up to 4,096 producers,
  dropped after 24 idle hours; docs warn out-of-window retries can duplicate, and batches
  require an explicit `PartitionId` (`docs/sdk/idempotent-producers.mdx:24,34`,
  `core/common/src/error/iggy_error.rs:354-357`).
- **Ephemeral JWT secrets:** Empty JWT secrets without `cluster.auth` invalidate tokens across
  restarts and disable follower HTTP forwarding (`docs/server/security.mdx:187-189`,
  `core/server/src/http/jwt.rs:109-124`).
- **Transport and SDK asymmetry:** HTTP omits consumer-group membership, and native foreign
  SDKs lag Rust in transports and uncertain-operation recovery
  (`docs/server/configuration.mdx:124`, `docs/sdk/introduction.mdx:20-22,55,152`).
- **Permissive older nested config tables:** Older nested structs omit `deny_unknown_fields`
  and ignore unknown TOML keys (`docs/server/configuration.mdx:63`,
  `core/configs/src/common/http.rs:62`).
- **Code TODOs:** Converting command codes to a `#[repr(u32)]` enum
  (`core/binary_protocol/src/codes.rs:25`) and completing unit tests for `HttpClient`
  (`core/sdk/src/http/http_client.rs:1289`).

## What this report does not establish

This section marks what was outside scope for this report and what sibling reports cover. It
also records where documentation disagrees with code or release behavior was not verified.

- **No runtime execution:** Nothing in Apache Iggy was built or run; throughput, noise,
  failover timings, and OTLP failure symptoms come from source and docs only.
- **Sibling-report domains omitted:** On-disk offset and snapshot formats (durability report),
  VSR replication and shard internals (runtime report), and `conformance/` harness internals
  (testing report) were not audited in depth.
- **Native foreign SDK codecs not audited line-by-line:** Only FFI manifests
  (`foreign/python/Cargo.toml:41,43`, `foreign/cpp/Cargo.toml:33,35`,
  `foreign/php/Cargo.toml:34,36`), Go and Node golden vectors
  (`foreign/go/internal/command/message_test.go:98-105`,
  `foreign/node/src/wire/message/message-batch.test.ts:43-48`), Swift fixture notes
  (`foreign/swift/README.md:684-696`), `docs/sdk/introduction.mdx:8-22`, and
  `.github/workflows/_test_conformance.yml:42-80` were read.
- **Docs-vs-code contradiction on unknown env vars:** `docs/server/configuration.mdx:63` says
  unknown `IGGY_` env vars reject startup, whereas
  `core/configs/src/configs_impl/file_provider.rs:148-176` rejects them only in debug builds
  and warns on stderr in release builds.
- **OTLP failure cause and release behavior not verified:** Neither
  `docs/server/configuration.mdx:384` nor `docs/server/monitoring.mdx:174` states why gRPC
  halts startup or HTTP drops OTLP exports, and the root cause was not verified. Because
  `server-0.10.0` shipped no `docs/` directory and its `logger.rs` and `consumer_message_ext.rs`
  differ from the pin, release runtime behavior for OTLP and repeated single-consumer
  `CommitAfter::Processing` failures was also not verified.

## Where to look

| File | Why it is worth opening |
| --- | --- |
| `core/metadata/src/stm/consumer_group.rs` | Sticky-fair `rebalance_members`, `PendingOwnership`, monotonic group IDs, revocation completion |
| `core/metadata/src/stm/stream/groups.rs` | `consumer_group_fence` separating poll rejection from drain-window offset commits |
| `core/binary_protocol/src/primitives/partition_history.rs` | `PartitionContext` carrying incarnation, owner generation, and metadata frontier to clients |
| `core/server/src/partition_reconciler/consumer_groups.rs` | `reconcile_pending_revocations`, `rebalancing_timeout`, `InstallConsumerGroupOwner` |
| `core/partitions/src/iggy_partition/construction.rs` | `matches_consumer_owner` fencing, `captured_offset_owner`, `consumer_group_drained` |
| `core/server/src/consumer_group/lease.rs` | Volatile primary `ConsumerGroupLiveness` leases and incomplete-report deferral |
| `core/server/src/consumer_group/liveness.rs` | `ConsumerSessionHeartbeat` aggregation, expired `Logout`, `RetireSession` barriers |
| `core/server/src/dispatch/host.rs` | Per-shard session reporting where `heartbeat.enabled` gates silent-session timeout |
| `core/common/src/types/message/poll_options.rs` | `CommitPolicy` (`Manual`, `OnRead`, `Auto`) and `AutoCommit` triggers |
| `core/partitions/src/producer_state.rs` | Per-partition `ProducerTable` (5 batches, 4,096 producers, 24h idle) and `admit` rules |
| `core/binary_protocol/src/consensus/header.rs` | Fixed 256-byte `RequestHeader`, `ReplyHeader`, and `EvictionHeader` wire framing |
| `core/common/src/error/iggy_error.rs` | Fixed `#[repr(u32)]` codes, retired gaps, `TransientNotAccepted` and `TransientNotCommitted` |
| `core/server/src/http.rs` | Shard-0 Axum routes including `/ping`, `/ready`, `/metrics`, and node metrics |
| `core/shard/src/poll/deferred.rs` | Deferred poll waiters, cross-shard `Mirror` and `Watch` pushes, `CommitGate`, `OversizedTurn` |
| `core/sdk/src/driver.rs` | Binary SDK retry and failover (`Driver::settle`) and `OnRead` partition-lane blocking |
| `core/configs/src/configs_impl/file_provider.rs` | Figment precedence, `RELOCATED_CONFIG_KEYS`, and debug-only unknown-env refusal |
| `core/bench/src/utils/rate_limiter.rs` | Governor `BenchmarkRateLimiter` with 100ms burst cap and random start-phase staggering |
