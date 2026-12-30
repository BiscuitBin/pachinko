# Apache Iggy: Runtime, Replication, and Scale

This report examines how Apache Iggy structures its server runtime, routes work across CPU
cores, enforces back-pressure, replicates data with Viewstamped Replication, serves reads,
shuts down, and operates on a single node. All pin citations come from commit
`9dd8a454f0aea89c19c649f32d164528fdc0a8ff` (server crate `0.10.1-edge.17`), compared against a
full checkout of tag `server-0.10.0` (`91e0206367aad2d30259f7d45203832b08ae84e7`), on
2026-12-29. Nothing in the Iggy repository was built, installed, or executed; all findings come
from reading and searching source files and documentation. As a correction to the starting
points, `core/peer_link` is a cross-cluster geo-replication client speaking the binary client
protocol rather than intra-cluster replica transport (`core/peer_link/src/lib.rs:18-23`), which
lives under `core/message_bus/src/replica/io.rs:216-250`. On-disk formats and fsync policy,
deterministic simulation, and client-facing consumer groups and wire protocols belong to
sibling reports.

## Summary

- The server assigns one pinned OS thread per CPU core, each running a single-threaded async
  runtime and owning disjoint partitions. Shard 0 also binds every listener and holds the sole
  writable copy of cluster metadata while owning partitions and serving clients by default
  (`[released]`, `core/server/src/boot/mod.rs:852-885`, `core/server/src/boot/mod.rs:997-1010`,
  `core/server/src/boot/listeners.rs:105-157`, `core/server/config.toml:838`,
  `core/server/config.toml:854`).
- On Linux, the async runtime requires kernel 5.19 or newer and disables its blocking fallback
  pool completely. Missing ring flags or unsupported runtime opcodes fail startup or panic
  rather than degrading silently (`[released]`, `core/server_common/src/executor.rs:73-97`,
  `core/server_common/src/diagnostics.rs:229-293`).
- Cross-shard requests travel via non-blocking sends on two bounded channels, with replies on
  per-request channels, and each shard's pump serializes the frames and consensus ticks it
  receives. A full request channel rejects client work immediately, whereas a full reply
  channel drops the answer permanently (`[released]`, `core/shard/src/lib.rs:1368-1375`,
  `core/shard/src/router.rs:496-655`).
- Both cluster metadata and every partition run independent Viewstamped Replication groups
  rather than one cluster log. Groups of five or more nodes cap write quorums at three while
  expanding failover quorums so the two still overlap (`[released]`,
  `core/consensus/src/impls.rs:212-264`).
- Under the default topic durability, a replica acknowledges a write once journaled, before any
  stable-storage barrier. Only persisted topics wait for durable disk copies before
  acknowledging (`[released]`, `prepare_ack_ready`, `send_prepare_ok`,
  `core/common/src/types/options/durability.rs:43-48`,
  `core/partitions/src/iggy_partition/persistence_state.rs:1405-1418`,
  `core/partitions/src/iggy_partition/repair.rs:1523-1560`).
- Every normal client read of messages or offsets is served only by that partition's leader. On
  `master`, that leader must also hold a fresh monotonic quorum lease from followers before
  answering (`[released]` primary-only, `[master]` lease, `core/shard/src/poll.rs:1546-1586`,
  `core/consensus/src/impls/commit.rs:184-217`).
- Cluster metadata reads run locally on any worker thread behind a read-your-writes wait.
  Linearizable HTTP metadata reads go to the metadata primary (307 or 503 otherwise), and
  `master` tightens this to a settled primary holding a quorum lease (`[released]` local wait
  and primary check, `[master]` settled check, `core/metadata/src/applied_frontier.rs:53-125`,
  `server-0.10.0:core/server/src/http/reads.rs:85-87`, `core/server/src/http/reads.rs:92-94`,
  `core/server/src/http/state.rs:456-469`).
- Different nodes lead different partitions at once, and the metadata leader rebalances
  leadership after restarts or failures. On `master`, nodes whose event loop lags on 10 ms
  consensus ticks shed partition leaders while keeping readiness probes green (`[released]`
  rebalancing, `[master]` shedding, `core/shard/src/primary_rebalance.rs:167-235`,
  `core/shard/src/overload.rs:40-95`).
- Dynamic cluster membership, non-voting learners, live partition moves, and online metadata
  voter changes exist on `master`, whereas `server-0.10.0` had static membership (`[master]`,
  `core/metadata/src/stm/cluster.rs:85-132`, `core/consensus/src/configuration.rs:347-460`).
- Replicated state handlers receive time solely via one leader-stamped monotonic timestamp with
  no peer-clock upper bound, so a fast leader clock pulls the floor forward cluster-wide
  (`[released]`, `core/consensus/src/impls/state.rs:1118-1176`).
- Failed worker threads are never restarted: a shard panic, shard error, or fatal partition
  commit drains and shuts down the whole server. Some metadata and superblock faults exit
  immediately without draining, while some untrusted partition state tombstones only that
  partition (`[released]`, `install_panic_hook`, `ShutdownOnDrop`,
  `core/server/src/boot/threads.rs:205-228`, `core/server/src/boot/threads.rs:334-355`,
  `core/server_common/src/fatal.rs:73-87`, `core/server/src/partition_helpers.rs:945-964`).
- Single-node mode runs the same consensus engine, superblocks, and client tables with a
  replica count of one rather than a separate local engine (`[released]`,
  `core/server/src/boot/topology.rs:249-273`).

## Terms

| Term | Meaning in Apache Iggy |
| --- | --- |
| Shard | One OS thread running a single-threaded `compio` executor and owning disjoint partitions. |
| Stream | Top-level namespace grouping related topics inside cluster metadata. |
| Topic | Named collection of ordered partitions sharing a replication factor and durability policy. |
| Partition | One append-only message log with its own offset sequence and consensus group. |
| Segment | Bounded on-disk file chunk holding a contiguous range of messages in a partition. |
| Producer | Client that appends message batches to a partition. |
| Primary | The single replica leading a consensus group and ordering its writes in a given view. |
| Backup | A non-primary voting replica that validates and replicates operations from the primary. |
| Learner | A non-voting replica catching up on a group's history before joining its voter roster. |
| View | Monotonically increasing leadership epoch in Viewstamped Replication, akin to a Raft term. |
| Op and prepare | One sequential operation number (`op`) and its replicated log envelope (`prepare`). |
| Superblock | Dual-slot durable header file (`PingPongSuperblock`) recording view and recovery state. |
| `IggyNamespace` | Packed 64-bit key combining stream ID (20 bits), topic ID (12 bits), and partition ID (20 bits). |

## Threading model, shard ownership, and core pinning

Each configured CPU core runs one OS thread—a shard—with its own single-threaded async runtime
and exclusive ownership of its partitions; Iggy's architecture guide describes partition
routing lookup and `left-right` metadata reads as lock-free
(`docs/introduction/architecture.mdx:38`, `docs/introduction/architecture.mdx:83-87`). Shard 0
binds every listener, hands accepted TCP and WebSocket sockets off to peer shards, and holds
the sole writable copy of cluster metadata while also owning partitions and serving clients by
default.

At startup, `bootstrap` spawns one `shard-{id}` OS thread per shard, capped strictly below
`OWNER_NONE` (at most 65,534 shards) (`[released]`, `core/server/src/boot/mod.rs:852-885`,
`core/server/src/boot/threads.rs:648-653`, `core/message_bus/src/lib.rs:170`). Other OS threads
spawned by the server include the main thread parked in `ShardHandles::join_all`, a stats
sampler, the Ctrl-C handler, log appenders, and `iggy-snapshot` workers (`[released]`,
`core/server/src/main.rs:149-159`, `core/server/src/boot/mod.rs:469`,
`core/server/src/snapshot.rs:87-88`). On `master`, the server may also spawn a cluster DNS
resolver pool, `iggy-fs`, `iggy-credentials`, `iggy-geo-link-dns`, and—on Linux when
`ipc.enabled` (default `true`) and `tcp.enabled` are set—`iggy-ipc-sweep` workers (`[master]`,
`core/server/src/main.rs:126-129`, `core/server_common/src/fs_utils.rs:348-350`,
`core/server/src/credential_refresh.rs:187-188`, `core/server/src/geo_links.rs:463-464`,
`core/server/config.toml:1122-1129`, `core/server/src/boot/ipc/linux.rs:50-77`,
`core/server/src/boot/ipc/linux.rs:385`). The Linux kernel also creates its own worker threads for
`io_uring`.

Shard 0 binds every listener (TCP, TCP-TLS, WebSocket, WSS, QUIC, HTTP, and replica TCP), owns
the metadata consensus group, holds the sole metadata write handle, and runs
`ShardZeroCoordinator` (`[released]`, `core/server/src/boot/mod.rs:997-1010`,
`core/server/src/boot/listeners.rs:105-157`, `core/server/src/boot/listeners.rs:220-365`); on
`master`, it also binds the Linux shared-memory IPC listener when `ipc.enabled` (default
`true`) and `tcp.enabled` are set (`[master]`, `core/server/config.toml:1122-1129`,
`core/server/src/boot/ipc/linux.rs:67-77`, `core/server/src/boot/ipc/linux.rs:130-142`).
Accepted TCP, TCP-TLS, WebSocket, and WSS sockets
are duplicated and delegated round-robin before reading a byte so target shards run TLS and
WebSocket handshakes; QUIC and HTTP stay on shard 0 (`[released]`,
`core/server/src/boot/listeners.rs:494-566`, `core/shard/src/coordinator.rs:352-542`,
`server-0.10.0:core/server/src/boot/listeners.rs:484-524`). Under `[cluster.coordinator]`,
`skip_shard_zero_for_clients` (default `false`) excludes shard 0 from delegated clients on
multi-shard nodes (`[released]`, `core/server/config.toml:838`), and
`skip_shard_zero_for_partitions` (default `false`) excludes it from partition ownership while
failing startup on single-shard nodes (`[master]`, `core/server/config.toml:854`,
`core/server/src/boot/mod.rs:2452-2464`).

Partitions map deterministically to local shards by `IggyNamespace`
(`docs/introduction/architecture.mdx:48`). In `server-0.10.0`,
`calculate_shard_from_consensus_ns` hashed the full 64-bit namespace with Murmur3-32 modulo
shard count (`[released]`, `server-0.10.0:core/shard/src/shards_table.rs:145-156`). On
`master`, `PartitionShards::shard_for_consensus_ns` hashes only stream and topic bits for a
base shard, rotates consecutive partition IDs in blocks, and shifts by one when shard 0 is
excluded (`[master]`, `core/shard/src/shards_table.rs:235-248`). Each shard caches routes in
`PapayaShardsTable` (`[released]`, `core/shard/src/shards_table.rs:83-166`).

Core selection uses `sharding.cpu_allocation` and `sharding.pin_cores`. The embedded default
TOML sets `"numa:auto"` and `pin_cores = true` (`[released]`,
`core/configs/src/server_config/server.rs:335-342`, `core/server/config.toml:962`,
`core/server/config.toml:971`), whereas `ShardingConfig::default` defaults to `All`
(`core/configs/src/server_config/sharding.rs:213`). Allocation accepts `"all"`, a count, a
range, `"numa:auto"`, or explicit NUMA rules (`core/cpu_allocation/src/lib.rs:43-69`,
`[released]`). On Linux, `capture_allowed_cpus` runs before pinning
(`core/server/src/main.rs:95-96`); each shard calls `ShardInfo::bind_cpu` (`sched_setaffinity`)
and, only on multi-node NUMA hosts, binds memory via `hwlocality` (`[released]`,
`core/server/src/shard_allocator.rs:231-309`, `core/server/src/shard_allocator.rs:494-495`).
Setting `pin_cores = false` disables both, and non-Linux targets make both no-ops
(`core/server/src/shard_allocator.rs:222-265`).

Several process-wide structures remain shared across shard threads:

| Shared structure | Sync mechanism | Role | Status and citation |
| --- | --- | --- | --- |
| `MuxStateMachine` | `left-right` (1 writer on shard 0) | Lock-free cross-shard metadata reads | `[released]`, `core/metadata/src/stm/mux.rs:41-78` |
| `AppliedFrontier` | `AtomicU64`, `Mutex<Waiters>` | Read-your-writes wait and freshness | `[released]`, `core/metadata/src/applied_frontier.rs:53-125` |
| `ReplicaOwnerTable` | Atomic slots, `PeerDirectory` | Routes peer frames to link shard | `[released]` (directory `[master]`), `core/message_bus/src/lib.rs:239-335` |
| `MemoryPool` | Global `OnceLock` of 28 queues | Pooled I/O buffers; spills to heap | `[released]`, `core/server_common/src/memory_pool.rs:106-120` |
| `ConnectionCap` | `static LIVE_CONNECTIONS` | Process-wide live socket cap | `[released]`, `core/message_bus/src/connection_cap.rs:41-94` |
| `RosterCells`, `ServerConfig`, `TaggedSender`s | `Arc`, atomics, `crossfire` | Bound ports, view, config, mesh | `[released]`, `core/server/src/boot/topology.rs:107-115` |
| `shutdown_flag`, `PrimaryHandoffGate`, `PeerExitCountdown` | `Arc<AtomicBool>`, condvar | Shutdown, handoff, drop order | `[released]` (handoff `[master]`), `core/server/src/boot/threads.rs:367-625` |
| `CommitGate`, `OversizedTurn` | `Arc<AtomicU64>` per fetch | Deferred-poll cancel vs commit | `[released]`, `core/shard/src/poll/deferred.rs:201-273` |
| `ENDPOINT_START` | `std::sync::Mutex<()>` | Serializes Linux IPC `umask` | `[master]`, `core/server/src/boot/ipc/linux.rs:58` |

## Async runtime and kernel requirements

Iggy uses `compio` on Linux `io_uring` instead of `tokio`. Iggy's architecture guide explains
that `epoll` cannot register regular files, forcing `tokio` onto a blocking thread pool (up to
512 threads by default) for disk I/O, whereas `io_uring` submits network and file I/O through
shared completion rings with batched syscalls (`docs/introduction/architecture.mdx:64-75`). The
guide cites historical v0.5.0 (`tokio`) versus v0.7.0 (`io_uring`) benchmarks at about
1,000 MB/s per node showing lower latency for 16 and 32 single-stream producers but higher P95
and P99 latency for 8 producers, noting these are not 0.10.0 measurements
(`docs/introduction/architecture.mdx:77-80`).

Each shard builds its runtime via `create_shard_executor` with ring capacity 4,096
(`IGGY_SHARD_RUNTIME_CAPACITY`), `IORING_SETUP_COOP_TASKRUN`, `IORING_SETUP_TASKRUN_FLAG`,
driver poll interval 128 (`IGGY_SHARD_EVENT_INTERVAL`), and `thread_pool_limit(0)` on every
non-macOS target (`[released]`, `core/server_common/src/executor.rs:23-31`,
`core/server_common/src/executor.rs:73-97`). On Linux, this enforces three requirements
(`[released]`, `core/server_common/src/diagnostics.rs:67-96`,
`core/server_common/src/diagnostics.rs:229-293`):

- **Linux 5.19 or newer:** Required for `COOP_TASKRUN` and `TASKRUN_FLAG`; comments forbid
  falling back to reduced flags, so older kernels fail boot with `EINVAL`
  (`core/server_common/src/executor.rs:70-72`).
- **Complete runtime `io_uring` opcodes:** Because `thread_pool_limit(0)` removes the blocking
  fallback pool, any unsupported opcode (common on WSL2 or cut-down kernels) triggers a runtime
  panic ("the thread pool is needed but no worker thread is running") and halts the server
  (`core/server_common/src/diagnostics.rs:33-34`,
  `core/server_common/src/diagnostics.rs:266-293`).
- **Locked memory and syscall permissions:** `RLIMIT_MEMLOCK`, seccomp, and
  `kernel.io_uring_disabled` (Linux 6.1 and newer) must allow ring syscalls or boot fails with
  `ENOMEM` or `EPERM` (`core/server_common/src/diagnostics.rs:78-96`,
  `core/server_common/src/diagnostics.rs:235-239`).

On macOS, `thread_pool_limit(0)` is excluded and `compio` uses its polling driver with a
blocking file-I/O pool (`core/server_common/src/executor.rs:90`,
`docs/introduction/architecture.mdx:75`). Docs say Windows uses IOCP
(`docs/introduction/architecture.mdx:70`), though `#[cfg(not(target_os = "macos"))]` still sets
`thread_pool_limit(0)`; Windows behaviour was not verified. One internal contradiction exists:
`core/server_common/src/diagnostics.rs:254-255` says the main thread uses default `io_uring`
settings, whereas `core/server/src/main.rs:110` builds `bootstrap_runtime` with
`create_shard_executor()`.

## Inter-shard communication and scheduling

Client sockets land on arbitrary shards while partitions live on fixed owning shards.
Cross-shard requests travel as typed frames over two bounded channels, with replies on
per-request channels. Each shard's pump serializes the frames and consensus ticks it receives,
while connection tasks, publish waiters, and HTTP register tasks run outside the pump on their
shard's executor (`core/shard/src/router.rs:101-105`, `core/server/src/dispatch/mod.rs:1101`,
`core/server/src/http/state.rs:803-819`).

`shard_mesh_channels` builds two bounded `crossfire` MPSC channels per shard (`[released]`,
`core/shard/src/lib.rs:1152-1185`). The main `inbox` (default 65,536, max 1,048,576,
`core/server/config.toml:979`) carries `ShardFrame` (`Consensus`, `Replica`, and `Lifecycle`
variants, at most 176 bytes, `core/shard/src/lib.rs:1383-1690`,
`core/shard/src/lib.rs:2115-2164`). The separate `reply_inbox` (default 1,024, max 1,048,576,
`core/server/config.toml:986`) carries only `ForwardClientSend` and `ReadinessUpdate` so
outbound replies and poll wakes do not queue behind consensus bursts
(`core/shard/src/lib.rs:1368-1381`).

All mesh sends use non-blocking `try_send` so a shard never blocks its reactor waiting for room
in another shard's channel (`[released]`, `core/shard/src/router.rs:411-450`,
`core/shard/src/coordinator.rs:322`). This suggests mesh sends cannot form circular
channel-full deadlocks on their own, though handlers still await per-request reply channels
under separate timeouts. Drop outcomes differ by lane and frame:

- A full main `inbox` rejects `PartitionSubmit` and `PartitionRead` immediately with
  `TransientNotAccepted`, meaning the request never reached the partition and is safe to retry
  (`[released]`, `core/shard/src/partition_reads.rs:527-535`,
  `core/shard/src/partition_reads.rs:848-880`).
- Dropped consensus frames increment `frame_drops_total` and recover through VSR repair, except
  four session register/logout forwards that have no retransmit and surface as a forward
  timeout plus SDK replay (`[released]`, `core/shard/src/router.rs:416-419`).
- On `reply_inbox`, a dropped `ForwardClientSend` is terminal—counted, logged, and lost so the
  client never gets its reply—whereas a refused `ReadinessUpdate` stays with its owner for the
  next flush (`[released]`, `core/shard/src/lib.rs:1371-1375`,
  `core/shard/src/parked_frames.rs:749-764`).

One task per shard (`run_message_pump`) drains its routed frames, queues, and consensus timers
in a `futures::select_biased!` loop ordered: stop signal, 10 ms consensus tick, deferred
deadline, fresh-upload deadline (`[master]`), `redispatch_queue`, main `inbox`,
`gated_metadata_frames` (`[master]`), `reply_inbox`, `partition_io`, `poll_completions`,
`deferred_polls`, and loopback (`[released]`, `core/shard/src/router.rs:496-655`;
`server-0.10.0:core/shard/src/router.rs:402-490` lacked the fresh-upload and gated-metadata
arms). Each main frame interleaves at most one `reply_inbox` frame and one poll completion
(`[released]`, `server-0.10.0:core/shard/src/router.rs:481-492`), plus up to two
`gated_metadata_frames` (`[master]`, `core/shard/src/router.rs:70`,
`core/shard/src/router.rs:799-838`); `cooperate()` yields every 64 events
(`core/shard/src/router.rs:64-97`). Frames for unmaterialized partitions park in `ParkedFrames`
up to 128 requests and 4 MiB per namespace, 16 MiB per shard, and 3 passes before shedding with
`TransientNotAccepted` (`[released]`, `core/shard/src/lib.rs:3503-3580`); `master` similarly
caps held reads (`MAX_HELD_READS` and `MAX_HELD_READS_PER_NAMESPACE`, `[master]`,
`core/shard/src/poll.rs:37`, `core/shard/src/poll.rs:194-208`).

Wrong-shard client requests travel across the mesh with a 1-slot reply channel: partition
writes send `PartitionSubmit` to the owning shard
(`core/server/src/dispatch/partition.rs:800-875`), and metadata writes send `MetadataSubmit` to
shard 0 (`core/server/src/dispatch/submit.rs:105-304`, `core/shard/src/router.rs:1813-1824`).
Outbound replica frames consult `ReplicaOwnerTable` and forward via `ForwardReplicaSend`
(`core/message_bus/src/lib.rs:2106-2167`, `core/shard/src/router.rs:1785-1794`).
`IggyMessageBus::send_to_client` by client ID alone always returns `ClientNotFound` in
production (`core/message_bus/src/lib.rs:2090-2099`). Instead, `send_host_frame` sends replies
to the originating connection: queued-request replies wait up to `client_write_stall_timeout`
via `send_to_client_instance_waiting`, whereas unqueued frames (overflow denies, heartbeat
evictions) use `send_to_client_instance` and close the connection immediately on a full queue
(`[released]`, `core/server/src/dispatch/failure.rs:183-211`).

## Request lifecycle: publish and poll

Client traffic moves from a socket on its home shard, across the mesh to the shard owning the
partition, and back to the socket writer. Writes replicate through the partition's VSR group
(on `master`, a placed batch is uploaded to object storage first and then replicated); message
reads stay off consensus and run inline from memory or off-pump from disk, though auto-commit
polls submit a replicated consumer-offset write (`core/shard/src/send_routes.rs:68-69`,
`core/shard/src/poll.rs:1607-1609`, `core/server/config.toml:1382-1383`).

```mermaid
sequenceDiagram
    participant C as Client Socket
    participant S0 as Shard 0
    participant H as Home Shard H
    participant O as Owner Shard O
    participant B as Backups

    C->>S0: TCP connect
    S0->>H: ClientConnectionSetup (dup fd)
    Note over H: reader_loop -> dispatch -> ClientDrain
    C->>H: SendMessages or PollMessages
    alt Publish (SendMessages)
        H->>O: PartitionSubmit + reply ch (try_send)
        Note over O: Place/Hold [master] or Direct
        O->>O: VSR Prepare (WAL barrier only if persisted)
        O->>B: Frozen Prepare (via ReplicaOwnerTable)
        B-->>O: PrepareOk (quorum_replication)
        O->>O: drive_commit + ClientTable receipt
        O-->>H: ReplyHeader on reply ch
    else Poll (PollMessages)
        H->>O: PollOnPrimary + reply ch
        O->>O: partition_state_rejection (primary; lease [master])
        alt Resident
            O->>O: dispatch_resident_poll (inline)
        else Disk or Remote
            O->>O: dispatch_disk_poll -> PollCompletionLane
        end
        O-->>H: PartitionReadReply on reply ch
    end
    H->>C: writer_loop write_vectored_all
```

### Life of a publish (`SendMessages`)

1. **Accept and connection tasks:** Shard 0 accepts the socket, acquires a `ConnectionPermit`,
   duplicates the fd, and sends `ClientConnectionSetup` to home shard `H`, where
   `install_client_conn` spawns `TcpTransportConn::run` (`reader_loop`, `writer_loop`,
   watchdog) and `spawn_client_dispatch` (`[released]`,
   `core/server/src/boot/listeners.rs:505-512`, `core/message_bus/src/installer/tcp.rs:77-176`,
   `core/message_bus/src/transports/tcp.rs:147-213`).
2. **Admission and cross-shard submit:** `enqueue_client_request` feeds `drain_client_requests`,
   where `ClientDrain::admit` caps in-flight tasks per connection at `client_queue_capacity`
   (256), serializing metadata writes to one at a time and consumer-progress ops per namespace
   and consumer (`[released]`, `core/server/src/dispatch/mod.rs:224-342`,
   `core/server/src/dispatch/mod.rs:500-593`). `dispatch_partition_request` then checks metadata
   freshness, resolves `IggyNamespace`, checks RBAC, waits up to `PARTITION_ADMISSION_BUDGET`
   for the shard route, and calls `relay_partition_reply` (`[released]`,
   `core/server/src/dispatch/partition.rs:154-288`). It `try_send`s `PartitionSubmit` to owner
   shard `O` and spawns a waiter with `PARTITION_SUBMIT_TIMEOUT` (20 s); timeout or a dropped
   reply channel returns `TransientNotCommitted`, leaving the outcome unknown so the client
   must replay with the same request ID (`[released]`, `core/shard/src/lib.rs:1104`,
   `server-0.10.0:core/shard/src/lib.rs:665`, `core/server/src/dispatch/partition.rs:839-852`).
3. **Owner routing and consensus:** `O`'s pump runs `dispatch_partition_submit`
   (`core/shard/src/parked_frames.rs:770-865`). On `master`, `SendMessages` chooses a
   `SendRoute` in `route_of`: `Place` uploads to object storage first for partitions that place
   batches (`places_batches()`), `Hold` waits behind writes on the opposite route, and `Direct`
   checks `backlog_pace`, which may delay the write or refuse it with `TransientNotAccepted`
   when rewrite backlog is full (`[master]`, `core/shard/src/parked_frames.rs:843-852`,
   `core/shard/src/send_routes.rs:66-74`, `core/shard/src/send_routes.rs:168-231`,
   `core/shard/src/send_routes.rs:377-405`,
   `core/partitions/src/iggy_partition/settings.rs:396-408`). On the direct VSR path, `O` builds
   a `PrepareHeader`, fans out a `Frozen` prepare via `replicate_frozen_prepare`, and queues its
   self-ack (`[released]`, `core/consensus/src/impls.rs:2395-2470`,
   `core/consensus/src/plane_helpers.rs:167-204`). Under default `Replicated` durability, a
   replica acknowledges once journaled, before any stable-storage barrier; only `Persisted`
   topics wait for durable disk copies via `PartitionIoLane` (`[released]`, `prepare_ack_ready`,
   `send_prepare_ok`, `core/common/src/types/options/durability.rs:43-48`,
   `core/partitions/src/iggy_partition/persistence_state.rs:1291-1299`,
   `core/partitions/src/iggy_partition/persistence_state.rs:1405-1418`,
   `core/partitions/src/iggy_partition/repair.rs:1523-1560`). Reaching
   `quorum_replication` acks drives `drive_commit`, records the `ClientTable` receipt, and
   replies on the carried channel (`core/partitions/src/iggy_partition/commits.rs:59-151`).
4. **Reply write and HTTP publish:** `H`'s waiter replies via `send_host_frame`, and
   `writer_loop` coalesces up to 256 frames into `write_vectored_all` (`[released]`,
   `core/message_bus/src/transports/tcp.rs:416-450`). HTTP publishes run on shard 0 under
   `admit_partition_write` or forward one hop to the primary with HMAC-signed
   `iggy-partition-route` and `iggy-relay-proof` headers (`[released]`,
   `core/server/src/http/admission.rs:34-49`, `core/server/src/http/forward.rs:153-217`).
   Default HTTP publish returns 201 after commit, whereas `?ack=none` checks local primary
   status and returns 202 before admission or commit while a detached task holds the admission
   budget until reply or deadline (`[released]`, `core/server/src/http/handlers.rs:1953-1967`,
   `core/server/src/http/admission.rs:43-48`,
   `server-0.10.0:core/server/src/http/handlers.rs:1661-1675`).

### Life of a poll (`PollMessages` and deferred polls)

1. **Ingress and cross-shard read:** Binary `PollMessages` runs inline on `drain_client_requests`
   until another frame arrives, when its pinned future moves to a child task (`[released]`,
   `core/server/src/dispatch/mod.rs:491-492`, `core/server/src/dispatch/mod.rs:1285-1300`).
   `handle_poll_messages` checks freshness, RBAC, and `minimum_metadata_op`, then sends
   `PartitionRead::PollOnPrimary` to owner shard `O` (`[released]`,
   `core/server/src/dispatch/partition.rs:1109-1224`,
   `core/server/src/dispatch/partition.rs:1496-1504`).
2. **Owner read and deferred polls:** `on_partition_read` enforces `partition_state_rejection`
   (`core/shard/src/poll.rs:436-605`, `core/shard/src/poll.rs:1546-1586`). Resident messages
   run inline (`dispatch_resident_poll`, `core/shard/src/poll.rs:683-722`), while disk or
   remote reads reserve a slot in `PollCompletionLane` (`COLD_POLL_SHARE` and
   `IMMEDIATE_REPLY_BYTES` cold splits on `[master]`, `core/shard/src/poll/completion.rs:56-98`)
   and run off-pump (`dispatch_disk_poll`, `core/shard/src/poll.rs:727-772`). `accept_poll_result`
   sends the poll reply before awaiting auto-commit offset replication (`[released]`,
   `core/shard/src/poll.rs:1588-1627`). Long-polling `PollMessagesDeferred` and `FetchMessages`
   park waiters in `DeferredPolls` (or `Mirror`s on `H`) using `CommitGate` and `OversizedTurn`
   (`[released]`, `core/shard/src/poll/deferred.rs:201-273`,
   `core/shard/src/poll/deferred.rs:891`).

## Back-pressure, queue bounds, and overload shedding

Nearly every queue between sockets, shards, consensus pipelines, and disk lanes has a hard cap
so sustained load turns into explicit client errors or TCP back-pressure rather than unbounded
heap growth. Some caps are soft—including `MemoryPool`, the journal-memory budget in buffered
mode, and admitting one oversize frame into an empty pending-request queue
(`core/server_common/src/memory_pool.rs:225-233`, `core/server/config.toml:1445-1447`,
`core/server/src/dispatch/mod.rs:307-308`). On `master`, Iggy adds a node journal memory budget
and a per-shard overload detector that sheds partition leaders off CPU-starved nodes.

| Queue or limit | Config or constant | Default | Consequence at limit | Status and citation |
| --- | --- | --- | --- | --- |
| Live sockets | `message_bus.connections_max` | Half raised `RLIMIT_NOFILE` | New socket closed at accept | `[released]`, `core/message_bus/src/connection_cap.rs:41-94` |
| Inbound socket queue | `client_queue_capacity` | 256 frames | Reader awaits (TCP back-pressure) | `[released]`, `core/server/config.toml:1574`, `core/message_bus/src/transports/tcp.rs:391` |
| Outbound socket queue | `client_queue_capacity`, `client_write_stall_timeout` | 256 frames, 30 s | Queued wait 30 s then close; unqueued close at once | `[released]`, `core/server/config.toml:1581`, `core/server/src/dispatch/failure.rs:183-211` |
| Pending conn queue | `MAX_QUEUED_CLIENT_REQUESTS`, `client_request_queue_bytes_max` | 1,024 reqs, 256 MiB | Immediate `TransientNotAccepted` (1 oversize allowed if empty) | `[released]`, `core/server/config.toml:1588`, `core/server/src/dispatch/mod.rs:307-315` |
| Conn in-flight drain | `ClientDrain` (`client_queue_capacity`) | 256 in flight; 1 metadata write; consumer progress serialized | Drain waits; excess frames stay in pending queue | `[released]`, `core/server/src/dispatch/mod.rs:500-593` |
| Shard `inbox` | `sharding.inbox_capacity` | 65,536 frames | Client gets `TransientNotAccepted`; consensus repairs | `[released]`, `core/server/config.toml:979`, `core/shard/src/partition_reads.rs:848-880` |
| Shard `reply_inbox` | `sharding.reply_inbox_capacity` | 1,024 frames | `ForwardClientSend` lost; `ReadinessUpdate` retries | `[released]`, `core/server/config.toml:986`, `core/shard/src/lib.rs:1369-1375` |
| Publish waiter | `PARTITION_SUBMIT_TIMEOUT` | 20 s | `TransientNotCommitted` (replay same ID) | `[released]`, `core/shard/src/lib.rs:1104`, `core/server/src/dispatch/partition.rs:839-852` |
| Parked frames | `MAX_PARKED_PER_NAMESPACE`, `MAX_PARKED_BYTES` | 128/ns, 4 MiB/ns, 16 MiB/shard | `TransientNotAccepted` after cap or 3 passes | `[released]`, `core/shard/src/lib.rs:3503-3580` |
| VSR pipeline | `metadata.` and `partition.prepare_queue_depth` | 32 (max 127), 64 queued | `TransientNotAccepted` (full) or `TransientNotCommitted` | `[released]`, `core/server/config.toml:1148`, `core/metadata/src/impls/metadata/commit_flow.rs:151-172` |
| Peer credits | `peer_queue_capacity`, `REPLICATION_BATCH_BYTES_MAX` | 4,096 frames, 32 MiB/backup | Lagging backup replays in order; peers unaffected | `[released]`, `core/server/config.toml:1563`, `core/consensus/src/replication.rs:26-95` |
| `PartitionIoLane` | `partition_io_capacity`, `partition_io_bytes_max` | 16 ops; omitted just above 4 GiB/shard | Queues file jobs; wedged job fail-stops node | `[released]`, `core/server/config.toml:1020-1028`, `core/shard/src/partition_io.rs:45-108` |
| `PollCompletionLane` | Shard cap, `COLD_POLL_SHARE`, `IMMEDIATE_REPLY_BYTES` | Half lane cold polls | `TransientNotAccepted` or `DeferredPollCapacityExceeded` | `[released]` (cold split `[master]`), `core/shard/src/poll/completion.rs:56-98` |
| Deferred polls | `sharding.deferred_poll_*` | 30 s; 1,024/shard; 64/sess; 16/64 MiB | Excess gets retryable error; byte cap queues FIFO | `[released]`, `core/server/config.toml:996-1018`, `server-0.10.0:core/server/config.toml:824-839` |
| HTTP writes/relays | `MAX_IN_FLIGHT_WRITES_*`, `FORWARDS`, `RELAY_TARGETS` | 32/sess, 128 global, 128 relays | HTTP 429 (session) or 503 (global/forward) | `[released]`, `core/server/src/http/admission.rs:34-100`, `core/server/src/http/forward.rs:217` |
| Long-term backlog | `backlog_pace` | Rewrite backlog ceiling | Delays direct `SendMessages` or `TransientNotAccepted` | `[master]`, `core/shard/src/send_routes.rs:208-227`, `core/shard/src/send_routes.rs:381-405` |
| Journal memory | `partition.journal_memory_node_bytes_max` | 8 GiB across partition shards | 3-step shed; step 3 drops repair entries | `[master]`, `core/server/config.toml:1424-1453` |
| `MemoryPool` | `[memory_pool]` | Soft cap | Falls back to ordinary heap allocation | `[released]`, `core/server_common/src/memory_pool.rs:225-233` |

Past its equal share of `journal_memory_node_bytes_max` (default 8 GiB), a partition-owning
shard sheds memory in three steps per tick: releasing cached batches from repair rings to
segments, flushing oldest committed ops to release batches, and finally dropping oldest ring
entries and checkpointed commands, which forces lagging backups needing them into state
transfer (`[master]`, `core/server/config.toml:1430-1445`). In buffered mode, each repair ring
still retains its newest entry, which can exceed the shard's share and logs a warning
(`core/server/config.toml:1445-1447`).

On `master`, `OverloadDetector` (`[cluster.overload]`) monitors 10 s windows (excluding
password-hashing CPU time via `note_password_check`): a window is late when fewer than 70
percent of 10 ms ticks run or p99 lateness exceeds 250 ms (`[master]`,
`core/shard/src/overload.rs:40-68`, `core/shard/src/overload.rs:186-221`,
`core/shard/src/overload.rs:243-248`). After 30 s of late windows, `tick_primary_handoff` sheds
partition primaries where accepting in-sync backups form a view-change quorum with this node
(`core/shard/src/primary_rebalance/shedding.rs:338-364`). Recovery takes 60 s of calm windows
with p99 lateness at most 10 ms (`core/shard/src/overload.rs:193-220`); metadata leadership
stays put and `GET /ready` keeps returning 200 because it checks only `metadata_ready()`
(`core/server/src/http/handlers.rs:223-229`).

## Replication with Viewstamped Replication

Iggy uses Viewstamped Replication (VSR)—a leader-based consensus protocol analogous in role to
Raft—for both cluster metadata and message data. Instead of one global log, shard 0 runs one
metadata consensus group across the cluster while each partition runs its own consensus group
on its owning shard, letting partitions replicate in parallel (`[released]`,
`docs/clustering/vsr.mdx:38-46`). Topics choose `replication_factor` from 1 through 32, capped
by cluster node count (default `cluster.default_replication_factor = "all"`,
`docs/clustering/multi-leader.mdx:25-36`, `core/metadata/src/impls/metadata.rs:3302-3325`,
`core/metadata/src/impls/placement.rs:425-432`); consensus caps voters at `REPLICAS_MAX` equals
32 (`core/consensus/src/impls.rs:212`, `[released]`; transport defines `MAX_REPLICAS` equals
256 at `core/message_bus/src/lib.rs:136`).

### Quorums, normal operation, and commit rule

To bound write latency on wide clusters, Iggy uses asymmetric quorums (`[released]`,
`core/consensus/src/impls.rs:218-264`): `quorum_replication(n)` is 2 when `n` is 2 and
`min(ceil(n / 2), 3)` otherwise (`QUORUM_REPLICATION_MAX` equals 3); `quorum_nack_prepare(n)`
is `n - quorum_replication(n) + 1` (1 when `n` is 2); and `quorum_view_change(n)` is the same
formula except that it is 2 when `n` is 2. In normal operation, the primary (`view % n`)
assigns a sequential `op`, chains `parent` checksums, stamps a timestamp, loops back its
self-ack, and broadcasts the `Frozen` prepare directly to every backup (`[released]`,
`core/consensus/src/plane_helpers.rs:167-204`). Backups validate checksums and chain order in
`on_replicate` and reply `PrepareOk`
(`core/partitions/src/iggy_partition/replication.rs:134-234`). Under the default `Replicated`
topic durability, a replica acknowledges once journaled, before any stable-storage barrier;
only `Persisted` topics wait for durable disk copies (`[released]`, `prepare_ack_ready`,
`send_prepare_ok`, `core/common/src/types/options/durability.rs:43-48`,
`core/partitions/src/iggy_partition/persistence_state.rs:1291-1299`,
`core/partitions/src/iggy_partition/persistence_state.rs:1405-1418`,
`core/partitions/src/iggy_partition/repair.rs:1523-1560`). Reaching `quorum_replication` acks
in `on_ack` advances `commit_max` and steps `commit_min` sequentially through `drive_commit`
(`core/consensus/src/impls/prepare_ok.rs:98-106`, `core/consensus/src/impls/state.rs:173-189`,
`core/partitions/src/iggy_partition/commits.rs:59-151`). Backups learn commits from
`Prepare.commit` or `Commit` heartbeats and return `CommitReply` frames feeding `CheckQuorum`
and `[master]` quorum leases (`core/consensus/src/impls/commit.rs:129-217`).

### View change, repair, and state transfer

Backup `NormalHeartbeat` expiry, primary `CheckQuorum` step-down, or `request_primary_transfer`
starts a view change (`[released]`, `core/consensus/src/impls/state.rs:94-131`,
`core/consensus/src/impls/view_change.rs:38-55`). Replicas collect `quorum_view_change`
`StartViewChange` votes (including self) before sending `DoViewChange`
(`core/consensus/src/impls/view_change.rs:115-160`) and persist `VsrState` to
`PingPongSuperblock` before sending any view-advertising frame
(`core/consensus/src/vsr_state.rs:86-159`, `core/shard/src/vsr_dispatch.rs:229-250`). On
`master`, voting in a higher view (`view < vote_view`) sets `acks_fenced()`, blocking acks in
lower views and flagging heartbeat replies so the old primary steps down (`[master]`,
`core/consensus/src/impls/construction.rs:1539-1543`, `docs/clustering/vsr.mdx:59`).

`DoViewChange` ships a header-only suffix of at most 128 headers (`DVC_HEADERS_MAX`) plus
`present_bitset` and `nack_bitset` (`[released]`, `core/consensus/src/impls.rs:272`,
`core/shard/src/lib.rs:4574-4681`). In `merge_view_change`, a trusted view-change quorum treats
absent ops as nacks and truncates an uncommitted op once `quorum_nack_prepare` trusted nacks
agree (`[released]`, `core/consensus/src/dvc_merge.rs:551-560`). On `master`, when fewer than a
view-change quorum trust their logs and every replica has reported, `unservable_discards` drops
any op above the reported commit point that no sender can serve so the view does not stall;
comments note this does not prove non-commit (`[master]`,
`core/consensus/src/dvc_merge.rs:76-92`, `core/consensus/src/dvc_merge.rs:541-550`). Missing
bodies in the winning suffix are repaired before `StartView`.

On restart, a replica boots in `Status::Recovering` and sends up to 5 `RequestStartView` probes
before calling an election (`[released]`, `core/consensus/src/impls/timers.rs:251-320`,
`core/consensus/src/impls/view_change.rs:441-470`). Runtime gaps debounced by 50 ticks (500 ms)
open `RequestPrepares` sessions (at most 3 armed per tick and 8 in flight per shard,
`[released]`, `core/shard/src/lib.rs:4019-4036`, `core/shard/src/lib.rs:4137-4287`). On
`RangeEvicted` or stalled repair rings, the replica falls back to chunked `StateTransfer` (at
most 4 in flight per shard) pulling manifest-named artifacts (`[released]`,
`core/shard/src/lib.rs:2383`, `core/shard/src/lib.rs:3300-3317`,
`core/consensus/src/state_manifest.rs:18-28`).

### Client sessions, deduplication, and departures from the 2012 VSR paper

Binary clients register via metadata `Operation::Register` in `ClientTable` (8,192 default
slots, ceiling 65,536, `[released]`, `core/consensus/src/impls.rs:288`,
`core/consensus/src/client_table.rs:152`). On the metadata plane, `check_request` treats only
`request > watermark` as new (gaps allowed; `RequestGap` was retired) and serves duplicates
from a reply ring of at least 5 replies with an 8 KiB soft budget (`[released]`,
`core/consensus/src/client_table.rs:160-192`, `core/consensus/src/client_table.rs:1153-1165`,
`core/server/src/http/submit.rs:176-178`). On partitions, a 4,096-client slice holds a 128-bit
`committed_window` for `SendMessages`, `StoreConsumerOffset`, and `DeleteConsumerOffset`;
`check_slice_request` also runs requests at or below `watermark` inside that window whose bit
is clear (`[released]`, `core/consensus/src/impls.rs:296`,
`core/consensus/src/client_table.rs:118-123`, `core/consensus/src/client_table.rs:2086-2099`).

Iggy cites Liskov and Cowling's 2012 VSR paper (`docs/clustering/vsr.mdx:6-10`). Waiting for a
view-change quorum of `StartViewChange` votes before `DoViewChange` follows that paper for
`2f + 1` groups (`core/consensus/src/impls/view_change.rs:45-47`). Iggy's docs name the
asymmetric quorum rule as differing from the usual `2f + 1` rule (`docs/clustering/vsr.mdx:63`,
`core/consensus/src/impls.rs:218-264`). Without a claim in Iggy's docs or comments about how
they compare to the paper, the implementation also uses header-only 128-entry DVC suffixes with
nack-quorum truncation and async body repair (`core/consensus/src/dvc_merge.rs:551-590`),
`CheckQuorum` step-down and `[master]` quorum leases
(`core/consensus/src/impls/commit.rs:129-217`), durable `PingPongSuperblock` carrying
`AdoptedView` and `HistoryCertificate` (`core/consensus/src/vsr_state.rs:149-175`), and
per-partition consensus groups instead of one cluster log. Code comments make two narrow
analogies to TigerBeetle—joining a view change from a higher-view prober and forfeiting a
lagging merged view (`core/consensus/src/impls/view_change.rs:622-627`,
`core/consensus/src/impls/view_log.rs:570-574`)—and contrast Iggy's named-artifact manifest
against TigerBeetle's content-addressed grid blocks
(`core/consensus/src/state_manifest.rs:21-28`).

## Read paths and consistency under replication

Iggy serves reads differently on its two planes: metadata reads can run locally on any shard
through lock-free `left-right` handles, whereas normal message and consumer-offset reads go
only to each partition's current primary (`docs/introduction/architecture.mdx:85-87`,
`docs/clustering/vsr.mdx:47-49`).

Any node and shard serves metadata reads from its local `left-right` read handle (`[released]`,
`core/server/src/dispatch/reads.rs:321-394`, `core/server/src/http/reads.rs:72-96`). Local
metadata reads wait on `AppliedFrontier` until the node applies at least
`watermark.max(minimum_metadata_op)`, bounded by six heartbeat intervals (3 s default;
`commit_broadcast_interval` in `server-0.10.0`, renamed `commit_busy_heartbeat_interval` on
`master`, `[released]` wait, `[master]` knob name, `core/server/src/dispatch/reads.rs:175`,
`core/server/src/dispatch/reads.rs:204-206`,
`server-0.10.0:core/server/src/dispatch/reads.rs:179-186`,
`core/metadata/src/applied_frontier.rs:119`). On `master`, local reads are refused immediately
(`TransientNotAccepted` on binary, `ReadError::RecoveryIncomplete` on HTTP) until post-restart
`storage_verified()` holds (`[master]`, `core/server/src/dispatch/reads.rs:326-328`,
`core/server/src/dispatch/reads.rs:465-476`, `core/server/src/http/reads.rs:413-415`). HTTP
routes asking for `Consistency::Linearizable` go to the metadata primary and return 307
redirect or 503 otherwise; `master` tightens that gate to `is_settled_metadata_primary()`,
requiring a settled primary with a fresh quorum lease and applied view start (`[released]`
primary check, `[master]` settled check, `server-0.10.0:core/server/src/http/reads.rs:85-87`,
`core/server/src/http/reads.rs:58-63`, `core/server/src/http/reads.rs:92-94`,
`core/server/src/http/state.rs:456-469`); HTTP middleware relays control-plane calls to the
metadata primary (`[released]`, `core/server/src/http/forward.rs:21-28`).

All normal client partition reads target the primary: binary `PollMessages` uses
`PollOnPrimary`, deferred polls and `FetchMessages` set `primary: true`, `GetConsumerOffset`
uses `ConsumerOffsetOnPrimary`, and HTTP polls use primary routes (`[released]`,
`core/server/src/dispatch/partition.rs:1277`, `core/server/src/dispatch/partition.rs:1496`,
`core/server/src/dispatch/partition.rs:2062`, `core/server/src/dispatch/fetch.rs:253`,
`core/server/src/http/handlers.rs:1683-1688`). Unchecked `PartitionRead::Poll` is used only by
migration import (`core/server/src/dispatch/import.rs:535`). In `partition_state_rejection`, a
normal backup returns `NotPrimary`, while a replica that is not a normal, non-transferring
primary (including a primary in a view change), a replica needing state transfer or changing
read history, or a primary before `applied_view_start()` returns `TransientNotAccepted`
(`[released]`, `core/shard/src/poll.rs:1546-1586`,
`server-0.10.0:core/shard/src/poll.rs:399-425`). On `master`, reads also return
`TransientNotAccepted` on `needs_superblock_persist()`, `has_observed_newer_view()`,
`is_learner()`, `sealed_source()`, or `!has_quorum_lease()`, where `has_quorum_lease()`
requires fresh acknowledging `CommitReply` heartbeats from a replication quorum on the
monotonic clock with no initial grace (`[master]`, `core/shard/src/poll.rs:1559-1576`,
`core/consensus/src/impls/commit.rs:180-217`). Ingress also checks
`AppliedFrontier::partition_requests_allowed`, requiring metadata quorum evidence within a
timeout plus 3 s (`heartbeat_timeout` armed when `cluster.enabled && cluster.nodes.len() > 1`
in `server-0.10.0`, renamed `commit_busy_heartbeat_timeout` and armed whenever `cluster.enabled`
is true on `master`, `[released]` gate, `[master]` knob and arming change,
`core/metadata/src/applied_frontier.rs:111`, `core/metadata/src/applied_frontier.rs:272-300`,
`core/server/src/boot/mod.rs:664-669`, `server-0.10.0:core/server/src/boot/mod.rs:389-393`).
HTTP relays non-primary partition requests one hop with HMAC-signed `iggy-partition-route` and
`iggy-relay-proof` headers (`[released]`, `core/server/src/http/forward.rs:29-49`,
`core/server/src/http/forward.rs:153-157`).

## Dynamic membership, reconfiguration, and multi-leader operation

In `server-0.10.0`, cluster membership was static. On `master`, Iggy adds online
reconfiguration so nodes join as learners, partitions move across nodes, and metadata voters
change without stopping the cluster. Multi-leader partition placement spreads primaries across
eligible nodes in both versions (`docs/clustering/vsr.mdx:47`), while `master` also adds
cross-cluster pull links.

Dynamic membership spans four crates on `master` (`[master]`): `ClusterState` tracks node
admission, evacuation, replacement, partition moves, and metadata voter changes
(`core/metadata/src/stm/cluster.rs:85-132`,
`core/metadata/src/impls/metadata/replication.rs:277-358`); `GroupConfiguration` pairs a
`ConfigurationEpoch`, ordered `ReplicaSet`, and `StorageIncarnation`
(`core/consensus/src/configuration.rs:26-450`); `join_cluster` handles learner join handshakes
(`core/server/src/join/mod.rs:248-262`); `MetadataTransitionDriver` drives metadata voter
cutovers (`core/server/src/boot/metadata_transition.rs:68-257`); and `PlacementCoordinator`
plus `Handovers` stage learners, commit cuts, and retire old copies
(`core/shard/src/placement_coordinator.rs:52-180`, `core/shard/src/handover.rs:66-170`). A
comment on `VsrState::configuration` states "This release writes only epoch 0"
(`core/consensus/src/vsr_state.rs:154-158`), even though non-zero epochs are persisted
(`core/consensus/src/impls/history.rs:96-107`); `ResolvedGroup::resolve` calls
`RecordedConfiguration::check_restored` only for static epoch-0 groups without a transition and
delegates non-zero epochs and moves to `GroupAuthority::restore`
(`core/server/src/partition_helpers/placement.rs:180-188`,
`core/consensus/src/configuration.rs:392-460`), so the restore paths do not conflict and only
that comment is stale.

Because each partition has its own consensus group, leadership is multi-leader across nodes
(`docs/clustering/multi-leader.mdx:6-23`, `[released]`). At creation, `assign_partitions`
spreads primaries across eligible voters (`[released]`,
`core/metadata/src/impls/metadata/placement_admission.rs:504-520`). Shard 0 of the metadata
primary runs `PrimaryRebalance`, probing peers every second and issuing aimed `PrimaryTransfer`
handoffs (`[released]`, `core/shard/src/primary_rebalance.rs:67`,
`core/shard/src/primary_rebalance.rs:167-235`, `core/consensus/src/impls/state.rs:94-131`). In
`server-0.10.0`, it ran one move at a time and probed only source and target
(`server-0.10.0:core/shard/src/primary_rebalance.rs:643-678`,
`server-0.10.0:core/shard/src/primary_rebalance.rs:890-950`). On `master`, it allows up to 512
concurrent moves (`REBALANCE_MOVES_INFLIGHT_MAX`) and probes extra voters to confirm a
view-change quorum whenever `quorum_view_change` exceeds 2 (`[master]`,
`core/shard/src/primary_rebalance.rs:117`, `core/shard/src/primary_rebalance.rs:2348-2392`).
Separately, `core/peer_link` implements `PeerLink`, a `compio`-native client pulling batches
from remote Iggy clusters into shadow partitions (`[master]`,
`core/peer_link/src/lib.rs:18-23`).

## State-machine boundaries and time

Iggy places networking, storage, state machines, and time behind Rust traits so production code
and the deterministic simulator can supply their own implementations
(`core/clock/src/lib.rs:20-22`, `core/shard/src/router.rs:525-527`). Metadata
`StateHandler::apply` is required to be deterministic over state, command, and one
primary-stamped timestamp, while non-replicated local storage helpers still call the OS clock
directly (`core/metadata/src/stm/mod.rs:176-181`).

The consensus layer defines `Consensus`, `Plane`, `PlaneIdentity`, `Pipeline`, `Project`, and
`Sequencer` (`[released]`, `core/consensus/src/lib.rs:38-235`), alongside `MessageBus`
(`core/message_bus/src/lib.rs:684`, `core/message_bus/src/lib.rs:2080`) and
`Journal`/`SuperblockStore`. Metadata commands implement `Command`, `StateHandler::apply`,
`StateMachine`, and `WithFactory` inside `MuxStateMachine` (`[released]`,
`core/metadata/src/stm/mod.rs:152-250`, `core/metadata/src/stm/mod.rs:356`,
`core/metadata/src/stm/mux.rs:78-160`). On `master`, `PartitionStateMachine` adds a trait
boundary for per-partition control commands (`[master]`,
`core/partitions/src/state_machine/registry.rs:70-126`). Time is injected through `Clock`
(`IggySystemClock`, wrapped in `ConsensusClock`), logical `TickClock`, and `MessageBus` clock
methods (`[released]`, `core/clock/src/lib.rs:25-31`, `core/clock/src/impls.rs:22-30`,
`core/consensus/src/impls.rs:101-119`, `core/consensus/src/vsr_timeout.rs:66`).

Replicated `apply` receives time solely via `PrepareHeader.timestamp`, stamped once by the
primary through `next_monotonic_timestamp()` (`now.max(prev.saturating_add(1))`, `[released]`,
`core/consensus/src/impls.rs:2435`, `core/consensus/src/impls/state.rs:1134-1147`) and adopted
by backups on append via `observe_prepare_timestamp`
(`core/consensus/src/impls/state.rs:1159-1176`, `core/metadata/src/stm/mod.rs:182-192`).
Comments record that Iggy has no Marzullo or peer-clock upper bound, so a runaway primary clock
lifts `last_timestamp` cluster-wide across view changes even if the prepare truncates before
commit, skewing retention and token expiry (`core/consensus/src/impls/state.rs:1123-1133`,
`core/consensus/src/impls/state.rs:1166-1171`). Outside replicated `apply`, partition storage
helpers call `IggyTimestamp::now()` directly for local segment expiry, eviction, creation
metadata, and tier uploads (`core/partitions/src/iggy_partition/segments.rs:1361`,
`core/partitions/src/iggy_partition/segments.rs:1398`,
`core/partitions/src/iggy_partition/construction.rs:129`,
`core/partitions/src/iggy_partition/uploads.rs:191`,
`core/partitions/src/iggy_partition/uploads.rs:843`). Four `IggyTimestamp::now()` calls in
`core/metadata/src/change_log/current.rs:710-858` sit inside `#[cfg(test)]` (`[test-only]`,
`core/metadata/src/change_log/current.rs:540`).

## Shutdown, panics, and supervision

Iggy does not supervise or restart individual shard threads. A shard panic, shard error, or
partition `FatalCommit` flips one global shutdown flag, drains sockets and journals within
bounded timeouts, tears down shards in safe `left-right` drop order, and exits non-zero; some
metadata and superblock faults exit the process immediately without draining, while some
untrusted partition state tombstones only that partition and leaves the server running
(`[released]`, `core/server/src/boot/threads.rs:205-228`,
`core/server_common/src/fatal.rs:73-87`, `core/server/src/partition_helpers.rs:945-964`,
`server-0.10.0:core/server/src/partition_helpers.rs:355-366`).

- **Panic and error propagation:** `install_panic_hook` catches panics even inside detached
  `compio` tasks, stores the first message in a `OnceLock`, and sets `shutdown_flag` to `true`;
  each shard also holds a `ShutdownOnDrop` guard (`[released]`,
  `core/server/src/boot/threads.rs:205-228`, `core/server/src/boot/threads.rs:334-355`).
- **Signals and primary handoff:** Boot exits with code 1 if Ctrl-C installation fails
  (`[released]`, `core/server/src/main.rs:149-156`). On `master`, in multi-replica clusters
  with `shutdown_primary_handoff_timeout` above zero (default 15 s), the first SIGINT runs
  `PrimaryHandoffGate` to hand off partition primaries before flipping `shutdown_flag`; a
  second signal or timeout proceeds immediately (`[master]`, `core/server/config.toml:1050`,
  `core/server/src/boot/threads.rs:71-86`, `core/server/src/boot/threads.rs:367-415`).
- **Drain watchdogs and wakeups:** `spawn_shutdown_watchdog` polls `shutdown_flag` every 50 ms
  and calls `bus.shutdown` with `shutdown_drain_timeout` (10 s), `finish_message_pump` drains
  journal flushes within that budget, and TCP watchdogs issue `SHUT_RD` to wake parked
  `io_uring` reads (`[released]`, `core/server/config.toml:1036-1042`,
  `core/server/src/boot/threads.rs:921-943`, `core/shard/src/router.rs:908-1091`,
  `core/message_bus/src/transports/tcp.rs:215-256`).
- **Drop order and wedged threads:** Shard 0 waits on `PeerExitCountdown` so `left-right`'s
  `WriteHandle` outlives peer `ReadHandle`s, skipped only if shard 0 panics (`[released]`,
  `core/server/src/boot/threads.rs:491-625`). `ShardHandles::join_all` polls every 25 ms and
  abandons threads still alive after `shutdown_join_timeout` (30 s) as `Wedged` (`[released]`,
  `core/server/config.toml:1056`, `core/server/src/boot/threads.rs:115-190`,
  `core/server/src/boot/threads.rs:250-267`).
- **Storage fail-stops and partition tombstoning:** Partition `FatalCommit` and exhausted fds
  shut the server down through the drain path, whereas `fatal()` calls such as superblock
  stalls past `superblock_wedged_fatal_timeout` (2 minutes) exit the process immediately,
  "Skipping destructors" (`[released]`, `core/server/config.toml:656`,
  `core/server_common/src/fatal.rs:73-87`, `core/shard/src/lib.rs:3048-3052`,
  `core/shard/src/lib.rs:3558-3560`, `core/shard/src/router.rs:500`,
  `core/server/src/main.rs:165-175`). Untrusted partition superblock or incarnation state
  tombstones only that partition without stopping the node (`[released]`,
  `core/server/src/partition_helpers.rs:945-964`,
  `server-0.10.0:core/server/src/partition_helpers.rs:355-366`,
  `server-0.10.0:core/server/src/partition_helpers.rs:571-580`). In `server-0.10.0`, both
  metadata and partition WALs already carried a `poisoned` flag rejecting further I/O; nothing
  in the release converted metadata journal poisoning into a process exit, whereas a failed
  partition WAL mutation already stopped the node through `FatalCommit` (`[released]`,
  `server-0.10.0:core/journal/src/partition_journal.rs:119`,
  `server-0.10.0:core/journal/src/partition_journal.rs:1141-1149`,
  `server-0.10.0:core/journal/src/prepare_journal.rs:212`,
  `server-0.10.0:core/partitions/src/persistence.rs:1329-1336`,
  `server-0.10.0:core/partitions/src/iggy_partition.rs:2352-2361`,
  `server-0.10.0:core/shard/src/router.rs:577-584`,
  `server-0.10.0:core/server_common/src/fatal.rs:30-49`). On `master`,
  `stop_on_poisoned_journal` exits the process immediately via `fatal()` with
  `FatalReason::MetadataJournalPoisoned` once the metadata WAL is poisoned (`[master]`,
  `core/journal/src/lib.rs:206-216`, `core/server_common/src/fatal.rs:49-52`,
  `core/shard/src/commits.rs:531`, `core/shard/src/lib.rs:3692`).

## Single-node mode

Default mode (`cluster.enabled` set to `false`) does not run a separate non-replicated engine.
It runs the same binary, shard mesh, VSR groups, superblocks, and deduplication tables with a
replica count of one, skipping cluster-only checks and multi-node drivers (`[released]`,
`docs/clustering/vsr.mdx:8`, `core/server/src/boot/topology.rs:249-273`).

- **Still runs:** Full shard mesh, metadata and partition VSR groups with `replica_count` equal
  to 1, `self_replica_id` equal to 0, and empty `peers`, `PingPongSuperblock`, and `ClientTable`
  (`[released]`, `core/server/src/boot/topology.rs:260-273`,
  `core/consensus/src/vsr_state.rs:67-72`). On plain TCP (`tcp.enabled` true and
  `tcp.tls.enabled` false), `start_via_replica_io` binds an ephemeral `ip:0` replica listener
  and spawns `run_replica_listener` while `connector::start` dials nothing; with TCP TLS or TCP
  off, `start_manual_runtime` skips that bind unless `cluster.enabled` is true (`[released]`,
  `core/server/src/boot/listeners.rs:110-128`, `core/server/src/boot/listeners.rs:342`,
  `core/message_bus/src/replica/io.rs:225-232`, `core/message_bus/src/connector.rs:60-149`,
  `server-0.10.0:core/server/src/boot/topology.rs:164-167`,
  `server-0.10.0:core/message_bus/src/replica/io.rs:208-215`).
- **Skips or simplifies:** Skips `with_partition_freshness`, the HTTP forwarding keyless-cluster
  warning, and—on `master`—state-transfer receive memory budgeting, the DNS resolver,
  `PrimaryHandoffGate`, and learner/transition drivers, while requiring initial root seeding
  when no persisted root exists (`[released]` freshness, HTTP warning, and root seeding,
  `[master]` receive budget and drivers, `core/server/src/boot/mod.rs:664-669`,
  `core/metadata/src/applied_frontier.rs:293-300`, `core/server/src/http.rs:147-152`,
  `core/server/src/boot/credentials.rs:231-232`, `core/server/src/boot/memory.rs:262-271`,
  `core/server/src/main.rs:126-129`, `core/server/src/boot/threads.rs:386-388`,
  `core/server/src/boot/mod.rs:1837-1916`). Post-restart storage verification skips whenever
  `voting_group` equals `Some(1)`—covering an ordinary single node and a one-voter cluster with
  `cluster.enabled` true (`[master]`, `core/server/src/boot/mod.rs:1369-1371`,
  `core/server/src/boot/mod.rs:1416-1425`). With `quorum_replication(1)` equal to 1, self-ack
  commits immediately and `has_quorum_lease()` returns `true` whenever `!acks_fenced()`
  (`[master]`, `core/consensus/src/impls/commit.rs:188-190`).
- **Single-replica fast paths:** When `replica_count` is 1, partitions batch superblock offset
  reservations via `offset_reservation_lease` (default 65,536 offsets), and recovery applies
  that reserved ceiling only for non-persisted durability because persisted topics recover
  exact append positions from their prepare WAL (`[released]`,
  `core/server/config.toml:1385-1397`, `server-0.10.0:core/server/config.toml:1140`,
  `core/partitions/src/iggy_partition/offset_frontier.rs:343-373`,
  `core/partitions/src/iggy_partition/offset_frontier.rs:766-805`,
  `server-0.10.0:core/partitions/src/iggy_partition.rs:2961-2965`,
  `server-0.10.0:core/partitions/src/iggy_partition.rs:3487-3494`). Single-replica persisted
  topics also fsync segment directories in `CommitPhase::SegmentDirectory` (`[released]`,
  `core/partitions/src/iggy_partition/commits.rs:112-120`).

## How this differs from pachinko today

The table below contrasts Iggy's runtime and replication model with pachinko's current
in-memory single-node service.

| Topic | Iggy | pachinko |
| --- | --- | --- |
| Threading | Up to 65,534 CPU/NUMA-pinned OS shard threads, each with a single-threaded `compio` executor (`core/server/src/boot/mod.rs:852-885`, `core/server_common/src/executor.rs:73-97`) | Multi-threaded `tokio` runtime with one owner task holding the entire `Queue` (`pachinko:crates/pachinko/src/serve.rs:131-135`, `pachinko:crates/pachinko/src/actor.rs:379-401`) |
| State layout | Metadata on shard 0 with `left-right` reads; partitions sharded across cores by `IggyNamespace` (`core/shard/src/shards_table.rs:235-248`, `core/metadata/src/stm/mux.rs:41-78`) | One unpartitioned `Queue` of pockets in `MemoryRecords` behind one `mpsc` inbox (`pachinko:crates/pachinko/src/actor.rs:50-53`, `pachinko:docs/explanation/architecture.md:225-232`) |
| Async I/O | `io_uring` requiring Linux 5.19 or newer with `thread_pool_limit(0)` (`core/server_common/src/executor.rs:73-97`, `core/server_common/src/diagnostics.rs:229-293`) | `tokio` and `axum` HTTP/1.1 with no `io_uring` or Linux kernel floor (`pachinko:crates/pachinko/src/serve.rs:131-138`, `pachinko:docs/decisions/0019-service-runtime-tokio-and-http.md:50-63`) |
| Back-pressure | Non-blocking `try_send` and bounded queue/byte caps returning `TransientNotAccepted` or HTTP 429/503 (`core/shard/src/partition_reads.rs:848-880`, `core/server/src/dispatch/mod.rs:307-315`) | `QueueHandle::ask` awaits room on a 1,024-slot channel (`NeverRefusedForCapacity`); a long wait hits `request_timeout` (30 s) and answers HTTP 408 (`pachinko:crates/pachinko/src/actor.rs:53`, `pachinko:crates/pachinko/src/http.rs:76-82`, `pachinko:crates/pachinko/src/http.rs:237`, `pachinko:crates/pachinko/src/config.rs:33`) |
| Timers vs work | 10 ms consensus tick runs inside each shard's `select_biased!` pump ahead of `inbox`, waiting behind the active frame (`core/shard/src/router.rs:561-579`) | Separate `ticker` sends one `Tick` per `--sweep-ms` on a 1-slot lane polled before `inbox`, yielding after every step (`pachinko:crates/pachinko/src/actor.rs:124-156`, `pachinko:crates/pachinko/src/actor.rs:386-401`) |
| Replication | Multi-group VSR with WAL, superblock, state transfer, and primary-only reads, active even single-node (`core/consensus/src/impls.rs:212-264`, `core/server/src/boot/topology.rs:249-273`) | Single-node in-memory `MemoryRecords` behind `PocketRecords`; no replication or persistence (`pachinko:docs/project/purpose-and-scope.md:46-49`, `pachinko:docs/explanation/architecture.md:210-224`) |
| Sessions | Binary `Operation::Register` in `ClientTable` with reply rings and 128-bit `committed_window` (`core/consensus/src/client_table.rs:118-216`) | No publisher or consumer joining (`pachinko:docs/decisions/0027-no-joining.md:11-16`); leases fenced by strictly rising UUIDv7 `LeaseId`s (`pachinko:docs/explanation/architecture.md:179-208`) |
| Effects and time | Trait seams (`Clock`, `MessageBus`, `Journal`, `StateHandler`) with replicated `next_monotonic_timestamp`; storage helpers still call `IggyTimestamp::now()` (`core/consensus/src/impls/state.rs:1134-1176`, `core/partitions/src/iggy_partition/segments.rs:1361`) | Mechanical crate and std-API bans in `libpachinko` (`just effects`); `Clock` and `LeaseIds` traits with fakes; `Queue` holds `latest` clamp (`pachinko:docs/decisions/0003-effects-behind-traits.md:33-54`, `pachinko:docs/explanation/architecture.md:78-135`) |
| Shutdown | Global `shutdown_flag`, panic hook, `PrimaryHandoffGate` (`[master]`), `PeerExitCountdown`, 30 s join timeout; `fatal()` exits immediately and untrusted partitions tombstone (`core/server/src/boot/threads.rs:71-267`, `core/server_common/src/fatal.rs:73-87`, `core/server/src/partition_helpers.rs:945-964`) | Four-task `JoinSet`; first exit sets `Readiness::Stopping` and `shutdown`, drains two `--shutdown-grace-ms` waits around `cut`, then aborts (`pachinko:crates/pachinko/src/serve.rs:211-316`) |

## Limits Iggy records itself

Iggy's source comments and documentation record the following explicit limits and open
trade-offs in this domain.

- **Pre-1.0 protocol instability and 32-node cap:** Cluster protocol and config can change
  before 1.0, there is no rolling upgrade from 0.9 to 0.10, and rosters cap at 32 nodes
  (`docs/clustering/vsr.mdx:12`, `docs/clustering/multi-leader.mdx:54`).
- **No peer-clock upper bound:** Without Marzullo or peer-clock sync, a runaway primary clock
  poisons `last_timestamp` cluster-wide across view changes and truncations
  (`core/consensus/src/impls/state.rs:1123-1133`,
  `core/consensus/src/impls/state.rs:1166-1171`).
- **Asymmetric NUMA boot refusal:** `numa:auto` sizes from the first NUMA node and refuses to
  boot with "Insufficient cores on node" if another node has fewer allowed cores
  (`docs/server/cpu-placement.mdx:71`).
- **Two-node liveness:** Two replicas halt writes if either copy is unavailable
  (`docs/clustering/vsr.mdx:63`, `docs/clustering/multi-leader.mdx:38`).
- **Pump tick starvation risk:** A `TODO(hubcio)` notes that folding `tick_partitions` into the
  pump makes consensus ticks wait behind an active frame's replication, fsync or rotation, and
  reply (`core/shard/src/router.rs:564-571`).
- **State-transfer offer hashing on the pump:** A `TODO` notes offer hashing runs on the pump
  and can stall consensus ticks (`core/shard/src/partition_transfer_serve.rs:600-601`).
- **Recovery commit-watermark lower bound:** A `TODO(hubcio)` notes recovery reads the commit
  watermark from the last WAL header rather than an explicitly persisted `(view, commit_op)`
  (`core/server/src/boot/recovery.rs:1095-1100`).
- **Hardcoded parked-frame pass limit:** A `TODO(krishna)` notes `MAX_PARKED_PASSES` (3) is not
  derived from `reconcile_periodic_interval` or SDK timeouts and gives no latency guarantee
  (`core/shard/src/lib.rs:3570-3579`).
- **Non-durable auto-commit on poll reply:** A poll reply leaves before offset-store
  replication completes (`core/shard/src/poll.rs:1607-1610`).
- **Soft memory-pool cap:** `MemoryPool` falls back to heap allocation rather than capping
  memory (`core/server_common/src/memory_pool.rs:225-233`).
- **HTTP forwarding clock-skew limit:** One-hop relay proofs expire after 10 s and require
  synchronized node clocks (`docs/clustering/multi-leader.mdx:50`).
- **Shared-memory link constraints (`[master]`):** `core/ipc` requires Linux, the same OS user,
  shared `/dev/shm` and `/tmp/iceoryx2`, exact `iceoryx2` patch version match, and has a TOCTOU
  gap between free-space check and pool creation (`docs/server/shared-memory-link.mdx:23-28`,
  `docs/server/shared-memory-link.mdx:60-63`).

## What this report does not establish

Several questions were not settled from static reading alone or belong to sibling reports.

- **Runtime behaviour under load:** Nothing in Iggy was built or run; throughput, tail latency,
  tick starvation under fsync stalls, and real failover times were not measured.
- **Durability, simulator, and client/consumer internals:** Covered by sibling reports;
  `PartitionIoLane`, `drive_commit`, `core/simulator`, SDK failover loops, and QUIC/WebSocket
  parsers were not audited line by line.
- **Windows `compio` operation:** Docs cite IOCP while `core/server_common/src/executor.rs:90-91`
  sets `thread_pool_limit(0)` on all non-macOS targets; Windows behaviour was not verified
  (`docs/introduction/architecture.mdx:70`).
- **Single-node boot against a multi-voter data directory:** Whether a directory holding a
  recorded multi-voter metadata group can boot with `cluster.enabled` set to `false` (leaving
  `voting_group` above 1 and arming storage verification) was not traced.
- **Locks on the publish path:** A sample of the code found no cross-shard lock taken for each
  publish or poll. Whether the `PeerDirectory` read lock or the free-space check takes one was
  not settled.
- **Leadership rebalancing at the release:** The exact quorum condition in `server-0.10.0`, and
  the conditions for handing leadership off under overload on master, were not compared in
  detail.
- **Geo-replication internals:** `core/peer_link/src/lib.rs:18-23` was verified as the
  cross-cluster pull client, while `core/server/src/geo_links.rs` and
  `core/shard/src/link_pulls.rs` were not audited line by line.
- **Doc and comment contradictions observed:** First,
  `core/server_common/src/diagnostics.rs:254-255` states the main thread uses default
  `io_uring` settings, whereas `core/server/src/main.rs:110` initializes `bootstrap_runtime`
  with `create_shard_executor()`. Second, `core/consensus/src/vsr_state.rs:154-158` comments
  that the release writes only epoch 0, whereas `core/consensus/src/impls/history.rs:96-107`
  writes non-zero epochs. Third, `core/configs/src/server_config/sharding.rs:213` defaults
  `cpu_allocation` to `All`, whereas embedded `core/server/config.toml:962` sets `"numa:auto"`.

## Where to look

| File | What it holds |
| --- | --- |
| `core/server/src/main.rs` | Startup, `RLIMIT_NOFILE`, bootstrap runtime, DNS resolver, Ctrl-C, `join_all` |
| `core/server/src/boot/mod.rs` | Shard thread launch, shared handles, single-node versus cluster boot |
| `core/server/src/boot/threads.rs` | Panic hook, `ShutdownOnDrop`, `PrimaryHandoffGate`, `PeerExitCountdown` |
| `core/server/src/boot/listeners.rs` | Shard 0 listeners, plain-TCP versus manual path, socket delegation |
| `core/server_common/src/executor.rs` | Per-shard `compio` `io_uring` builder (`COOP_TASKRUN`, `thread_pool_limit(0)`) |
| `core/shard/src/router.rs` | Single-writer `run_message_pump`, `select_biased!`, interleaving, drain |
| `core/shard/src/shards_table.rs` | Deterministic `IggyNamespace` sharding and `PapayaShardsTable` |
| `core/shard/src/send_routes.rs` | `[master]` `Place`/`Hold`/`Direct` send routing and backlog pacing |
| `core/shard/src/poll.rs` | Primary partition reads, `partition_state_rejection`, resident vs disk polls |
| `core/shard/src/overload.rs` | `[master]` 10 ms tick-lateness `OverloadDetector` and thresholds |
| `core/shard/src/primary_rebalance.rs` | Metadata-primary partition rebalancing and `PrimaryTransfer` grants |
| `core/server/src/dispatch/partition.rs` | Partition write/poll admission, cross-shard handoff, submit timeout |
| `core/consensus/src/impls.rs` | Core VSR state, asymmetric quorums, pipeline limits, `ConsensusClock` |
| `core/consensus/src/impls/commit.rs` | `CommitReply`, `CheckQuorum`, and `[master]` monotonic `has_quorum_lease` |
| `core/consensus/src/configuration.rs` | `[master]` `GroupConfiguration`, `ConfigurationEpoch`, `GroupAuthority::restore` |
