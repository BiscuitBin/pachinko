# Apache Iggy: Durability and Recovery

This report covers durability, on-disk formats, crash recovery, checkpoints, state restoration,
replay determinism, retention, tiered storage, format upgrades, and single-node mode in Apache
Iggy as prior art for pachinko. Every Iggy citation refers to pin
`9dd8a454f0aea89c19c649f32d164528fdc0a8ff` (server `0.10.1-edge.17`), compared against tag
`server-0.10.0` (commit `91e0206367aad2d30259f7d45203832b08ae84e7`). All files were read on
`2026-12-29`, and nothing from Iggy was built, installed, or run.

## Summary

- Iggy isolates catalog metadata and per-partition message traffic into separate write-ahead
  logs. Master adds a second per-partition log for internal state-machine commands
  (`[released]` for metadata and partition data logs, `[master]` for commands;
  `core/metadata/src/impls/recovery.rs:850-851`, `core/partitions/src/persistence.rs:87-95`).
- Both planes store consensus identity and checkpoint pointers in a two-slot superblock pair so
  every write preserves one prior copy. A corrupt slot blocks boot on metadata, whereas on a
  partition it tombstones only that partition while the server starts (`[released]`;
  `core/journal/src/superblock.rs:253-273`, `core/server/src/partition_helpers.rs:945-963`).
- By default, acknowledged message sends and offset updates wait for in-memory quorum
  replication rather than a disk sync. Persisted topics wait for parallel data and log syncs
  followed by a synced frontier slot (`[released]`;
  `core/common/src/types/options/durability.rs:43`,
  `core/journal/src/partition_journal.rs:1111-1135`).
- Single-node mode runs the same consensus and storage stack with a synthetic one-replica
  group. On persisted topics it forces a flush before replying, and it pre-reserves offset
  blocks in the superblock so crashes never reuse offsets (`[released]`;
  `core/partitions/src/iggy_partition/commits.rs:744-751`,
  `core/configs/src/server_config/partition.rs:115`).
- A failed metadata append whose consensus claim rolls back cleanly keeps the server running on
  both the release and master. A poisoned metadata log, unrollable claim, wedged superblock, or
  failed partition commit stops the process (`[released]` for rollback refusal, wedged
  superblock, and partition fatal commit, `[master]` for append poisoning;
  `core/metadata/src/impls/metadata/plane.rs:745-771`,
  `core/partitions/src/iggy_partition/commits.rs:781-793`).
- Startup recovery truncates provable torn tails on the metadata log and on message segments,
  while refusing interior damage. On partition logs, `0.10.0` silently truncates past an intact
  frontier and refuses bad tails after frontier damage, whereas master walks past an intact
  frontier, keeps certified records, and discards the rest with a warning (`[released]` for
  metadata, segments, and `0.10.0` partition behavior, `[master]` for intact-frontier walk and
  warning; `core/journal/src/prepare_journal/scan_tail.rs:95-120`,
  `core/journal/src/partition_journal.rs:1614-1685`).
- A restarted cluster node waits in recovery before participating: `0.10.0` probes for the live
  primary's view and falls back to an election, whereas master waits for every other voter to
  answer before voting or acknowledging writes (`[released]` for `0.10.0` probe, `[master]` for
  every-voter probe; `core/consensus/src/impls/construction.rs:1169-1177`,
  `core/consensus/src/impls/view_change.rs:57-59`).
- Checkpoints write durable replacement files first, advance the superblock or frontier second,
  and trim old log entries last. Master splits metadata snapshots into a root file plus
  numbered immutable stream segment files (`[released]` for ordering and partition checkpoints,
  `[master]` for segmented metadata snapshots;
  `core/metadata/src/impls/metadata/checkpoints.rs:421-470`,
  `core/partitions/src/iggy_partition/persistence_state.rs:940-1008`).
- Identifiers, retry receipts, and producer deduplication windows survive restarts through
  deterministic free-key sets, monotonic counters, and checkpointed tables (`[released]` for
  arenas, counters, and producer table, `[master]` for `ICT6` client table;
  `core/metadata/src/stm/id_slab.rs:18-90`, `core/partitions/src/producer_state.rs:35-68`).
- Client connections and consumer-group liveness leases are never logged and reset on restart
  or leader change. Recovered group members get a fresh 36-second default grace window before
  unrenewed members are logged out (`[released]`; `core/server/src/session_manager.rs:108-162`,
  `core/server/src/consumer_group/lease.rs:229-260`).
- Replay determinism bans clock and allocator reads inside state-machine application. The
  leader stamps a monotonic timestamp on each entry, and pre-consensus rewriters resolve random
  inputs before replication (`[released]`; `core/metadata/src/stm/mod.rs:176-192`,
  `core/server/src/users.rs:20-27`).
- Retention trims sealed segments up to the slowest committed consumer offset except for
  locally evicted tiered copies, and key-based compaction was not found. Most of tiered
  storage and a separate upgrade CLI live on master, where format markers refuse `0.10.0` disks
  (`[released]` for local retention, `[master]` for tiered storage and upgrades;
  `core/partitions/src/iggy_partition/segments.rs:971-979`,
  `core/server/src/boot/mod.rs:144-162`).

## Terms

This report uses Iggy's terms for Iggy and pachinko's terms for pachinko. The table below
explains the Iggy and consensus terms referenced throughout.

| Term | Plain meaning in Iggy |
| :--- | :--- |
| Viewstamped Replication (VSR) | Leader-based consensus protocol ordering and replicating mutations across nodes. |
| View | Monotonic leadership term naming one primary replica per consensus group. |
| Primary and backup | Primary accepts writes and numbers ops; backups journal (persisting first only where the operation requires it) and acknowledge. |
| Prepare and commit | Numbered, checksummed mutation proposed by the primary; commits once a quorum acknowledges it. |
| Quorum | Replica count needed to decide; replication quorums commit writes, view-change quorums elect views. |
| Consensus plane | One of two independent replication layers: metadata for catalog state, partitions for data and offsets. |
| Shard | Pinned thread running a single-threaded `compio` I/O loop over disjoint partitions; shard 0 owns metadata. |
| Write-ahead log (WAL) | Append-only log of prepares, written before or after application depending on policy, so restarts can replay history. |
| Frontier | Two-slot file in a partition WAL directory recording the newest synced generation, length, and op. |
| Superblock | Two-slot pair (`superblock.a` and `superblock.b`) holding consensus identity, view, and checkpoint pointers. |
| Segment and sparse index | Sequential `.log` batch file paired with a headerless `.index` mapping offsets to byte positions. |
| Materialization | Writing committed message batches from memory into segment `.log` and `.index` files on disk. |
| Checkpoint | Durable snapshot or receipt plus flushed files enabling pointer advance and WAL trimming. |
| Fence or tombstone | Quarantining a damaged partition copy to rejoin peers, or leaving it unrouted offline on disk. |
| Tiered storage and long-term log | Master-only object-store archiving where sealed or rewritten segments live remotely so local copies evict. |

## Journals and what is logged

Iggy maintains separate write-ahead logs for catalog metadata and for each partition. Except
for single-replica `AckLevel::NoAck` consumer-offset updates, durable mutations enter one of
those logs as a numbered `PrepareHeader` record, while connections, liveness leases, and caches
stay volatile.

### Metadata write-ahead log

Shard 0 exclusively owns the catalog WAL at `metadata/journal.wal` (`[released]`;
`core/server/src/boot/mod.rs:997-1003`, `core/metadata/src/impls/recovery.rs:850-851`). Each
record packs a 256-byte `PrepareHeader` plus wire-format body, capped at 64 MiB
(`MAX_ENTRY_SIZE`) with no alignment padding (`[released]`;
`core/journal/src/prepare_journal.rs:47`, `core/journal/src/prepare_journal.rs:1572-1620`).
`PrepareJournal` indexes recent headers in a ring sized by `[metadata] journal_slots`, whose
default grew from `1024` in `server-0.10.0` to `65_536` on master (`[master]`;
`core/configs/src/server_config/metadata.rs:65`,
`core/configs/src/server_config/metadata.rs:131`).

This WAL logs session login and logout, client catalog operations (users, tokens, streams,
topics, partitions, and consumer groups), and resolved control commands such as partition
truncation and stream-key rewrapping (`[released]`;
`core/binary_protocol/src/consensus/operation.rs:24-150`). Master adds geo-origin retirement,
cluster membership changes, and their resolved control ops (`[master]`;
`core/binary_protocol/src/consensus/operation.rs:91-158`).

### Partition write-ahead logs

Each partition stores WALs under `prepares-{created_revision}/` (`[released]`;
`core/server/src/partition_helpers.rs:443`). Metadata stamps every `Partition` with a monotonic
`created_revision` so deleting and recreating a partition with the same ID forces local
teardown before rebuild (`[released]`; `core/metadata/src/stm/stream.rs:169-173`).

In `server-0.10.0`, each partition owns one `PartitionPrepareJournal` (`[released]`). On
master, `Logs<S>` pairs two journals sharing one op sequence (`[master]`;
`core/partitions/src/persistence.rs:87-95`):

- The `data` log (`prepares-{gen}.wal` plus `frontier`) records sends, consumer-offset updates
  and deletes, session retirements, group-owner updates, and history transitions
  (`[released]`), plus `RollSegment` (`[master]`;
  `core/binary_protocol/src/consensus/operation.rs:163-191`).
- A lazily created `commands` log (`state-machines/prepares-{gen}.wal` plus `frontier`) records
  `StateMachineCommand` entries for partition state machines such as tiered storage and release
  activation (`[master]`; `core/partitions/src/persistence.rs:87-95`,
  `core/binary_protocol/src/consensus/operation.rs:183-187`).

With segment storage enabled, `SendMessages` stores only the 256-byte header plus a 32-byte
`SegmentReference` in the WAL while hard-linking the `.log` file into the WAL directory
(`[released]`; `core/journal/src/partition_journal.rs:117-121`,
`core/journal/src/partition_journal.rs:2721-2736`). Other partition ops store bodies inline
(`[released]`).

### State that is never logged

- Connections, addresses, per-connection metadata watermarks, and fetch chains in
  `SessionManager` (`[released]`; `core/server/src/session_manager.rs:108-162`).
- Primary-owned `ConsumerGroupLiveness` leases and `Instant` heartbeat deadlines (`[released]`;
  `core/server/src/consumer_group/lease.rs:18-63`,
  `core/server/src/consumer_group/lease.rs:170-196`).
- Evicted repair rings, `SystemStats` probes, and read or poll queries (`[released]`;
  `core/server/config.toml:1399-1453`, `core/server/src/sysinfo_probe.rs:38-60`).
- Per-shard tiered-storage `ReadCache` contents (`[master]`;
  `core/configs/src/server_config/tiered_storage.rs:378-400`).

## On-disk formats, checksums, and markers

Almost every on-disk file uses little-endian binary framing guarded by `XxHash3_64` checksums;
only metadata snapshots use MessagePack (`rmp-serde`) with a trailing checksum. Explicit
markers and version fields allow startup to reject incompatible directories.

| Artifact | Layout | Checksum | Marker or version | Status |
| :--- | :--- | :--- | :--- | :--- |
| `storage-format` | UTF-8 line, at most 64 bytes | Exact match | `IGGY-METADATA-SEGMENTS-1\n` (`core/server/src/lib.rs:45`, `core/server/src/boot/mod.rs:144-162`) | `[master]` (`0.10.0`: `IGGY-METADATA-CHANGE-LOG-1\n`) |
| `storage.identity` | 47 bytes: magic, version, cluster, node, incarnation, checksum | `XxHash3_64` over bytes 0 to 39 | `SIDN`, v1 (`core/server/src/storage_identity.rs:30-34`, `core/server/src/storage_identity.rs:101-125`) | `[master]` |
| `superblock.a` and `.b` | 28-byte header, `VsrState` (at most 64 KiB), 8-byte checksum | Trailing `XxHash3_64` | `SBLK`, writes v2, reads v1 and v2 (`core/journal/src/superblock.rs:58-64`, `core/journal/src/superblock.rs:329-362`) | `[released]` (`VsrState` v3 `[master]`) |
| `metadata/journal.wal` | Unaligned `Message<PrepareHeader>` (256-byte header plus body) | Header and body checksums | `Command::Prepare` (`core/journal/src/prepare_journal.rs:47`, `core/journal/src/prepare_journal.rs:1572-1620`) | `[released]` |
| `metadata/snapshot.bin` and `streams-*.seg` | MessagePack root plus numbered stream segment files | Trailing `XxHash3_64`; paired with superblock | Reads v21 to v31; writes v25 and v28 to v31 (`core/metadata/src/stm/snapshot.rs:122-154`, `core/metadata/src/impls/metadata/snapshot_io.rs:182-246`) | `[master]` (`0.10.0`: v15 monolithic) |
| `prepares-{gen}.wal` | 32-byte prefix plus payload, padded to 4096-byte blocks | `XxHash3_64` per frame; prepare checksums on open | `INLINE_RECORD` (0) or `SEGMENT_RECORD` (1) (`core/journal/src/partition_journal.rs:53-122`, `core/journal/src/partition_journal.rs:2697-2753`) | `[released]` (`commands` `[master]`) |
| `prepares-{rev}/frontier` | Two 4096-byte slots overwritten by sequence parity | `XxHash3_64` over slot bytes 16 onward | `IGGYWAL4`, or `IGGYWAL5` when sealed (`core/journal/src/partition_journal.rs:65-116`) | `[released]` (`IGGYWAL5` `[master]`) |
| `{start:020}.log` | Contiguous 256-byte `BatchHeader` and 48-byte message frames | Per-message `XxHash3_64` and `batch_checksum` | 204 zeroed reserved header bytes (`core/binary_protocol/src/batch.rs:175-308`, `core/binary_protocol/src/batch.rs:647-691`) | `[released]` |
| `{start:020}.index` | Headerless 24-byte tuples: offset, timestamp, position | None (derived; rebuilt from `.log`) | None (`core/partitions/src/iggy_index.rs:18-32`) | `[released]` |
| `offsets/{kind}/{id}` | 16 bytes: offset plus checksum (reads legacy 8-byte) | `XxHash3_64` over offset | None (`core/partitions/src/offset_storage.rs:54`, `core/partitions/src/offset_storage.rs:276-295`) | `[released]` |
| `receipts-{op}.checkpoint` | `IRP2` header, `ICO1` tables, optional `IGGYSMS1`, trailer | `split_verified_trailer` | `IRP2`; `ICO1` reads v8 to v17 (`core/partitions/src/state_transfer.rs:115-179`, `core/partitions/src/state_transfer/retry_checkpoints.rs:132-149`) | `[released]` (v11 to v17 and `IGGYSMS1` `[master]`) |
| `remote.chain` and `manifest.bin` | `remote.chain`: 48-byte header, 104-byte records; `manifest.bin`: header, writer, segments | Per-record checksums, BLAKE3, and CRC32C trailers | `IGGYCHN1` and `IGGYMAN2` (reads `IGGYMAN1` and `IGGYMAN2`) (`core/partitions/src/segment_chain.rs:57-93`, `core/object_store/src/manifest.rs:28-71`) | `[master]` |

Three versioning rules differ between `server-0.10.0` and master:

- Healthy static installs write `VsrState` recovery version 2, carrying `offset_reserved` and
  `adopted_view` (`[released]`; `core/consensus/src/vsr_state.rs:44-49`,
  `core/consensus/src/vsr_state.rs:151-159`). Master writes version 3 only for a dynamic
  configuration or pending storage recovery (`[master]`;
  `core/consensus/src/vsr_state.rs:47-53`).
- `receipts-{op}.checkpoint` stores offsets, the partition slice of `ClientTable`, group
  owners, and `ProducerTable` inside `ICO1` (`[released]`;
  `core/partitions/src/state_transfer.rs:721-766`). Master adds `ICO1` versions 11 to 17 and an
  optional `IGGYSMS1` state-machine snapshot (`[master]`;
  `core/partitions/src/state_transfer.rs:115-139`,
  `core/partitions/src/state_machine/snapshot.rs:23-40`).
- `server-0.10.0` writes a monolithic format-15 `metadata/snapshot.bin` (`[released]`). Master
  stores non-stream state in `snapshot.bin` plus `(id, len, checksum)` references to immutable
  `streams-{id:016x}.seg` files (`[master]`;
  `core/metadata/src/impls/metadata/segments.rs:127-184`,
  `core/metadata/src/impls/recovery.rs:1923-1938`).

## Write path and durability guarantees

Iggy decouples quorum replication from disk synchronization through per-topic durability
policies. Every disk-backed partition opens `PartitionPersistence` regardless of cluster mode
or policy, while metadata writes sync each entry before acknowledging.

### Metadata write path

Catalog mutations pass through pre-consensus rewriters and enter shard 0's VSR pipeline
(`[released]`; `core/server/src/boot/mod.rs:997-1003`, `core/server/src/rewrite.rs:18-35`).
`PrepareJournal::append` writes each entry and calls `fdatasync` (`DataFile::sync` via
`sync_data`), and backups persist before sending `PrepareOk` (`[released]`;
`core/journal/src/prepare_journal.rs:1636-1653`, `core/server_common/src/disk_io.rs:284-286`).
On commit, `WriteCell::apply` updates the left-right catalog and publishes reads to peer shards
(`core/server/src/boot/mod.rs:1001-1003`). This suggests an acknowledged metadata write
survives process crashes and power loss on the acknowledging node or quorum, provided storage
honors synchronization (inference from `core/journal/src/prepare_journal.rs:1636-1653`).

### Partition write path

Disk-backed partitions process writes through five stages
(`core/server/src/partition_helpers/recovery.rs:276`,
`core/server/src/partition_helpers.rs:2478-2484`):

1. **Free-space reserve** (`[master]`): Before consensus, the primary checks
   `[node] free_space_reserve` (default `1 GiB`, sampled every second minus in-flight bytes).
   Below that reserve, new message sends fail with `FreeSpaceReserveReached` (HTTP 507)
   (`core/server/src/sysinfo_probe.rs:97-126`, `core/server/config.toml:2314-2343`).
2. **Stamping and offset reservation** (`[released]`): The primary assigns offsets and copies
   `PrepareHeader.timestamp` into `BatchHeader.base_timestamp`
   (`core/partitions/src/iggy_partition/io_work.rs:92-122`). Single-replica partitions first
   extend `VsrState.offset_reserved` by `offset_reservation_lease` (`65_536` default) so
   crashes never reuse offsets (`core/configs/src/server_config/partition.rs:115`,
   `core/consensus/src/vsr_state.rs:137-151`). The prepare enters memory and
   `PartitionPersistence`.
3. **Persistence barrier** (`[released]` for base ops, `[master]` for `StateMachineCommand` and
   `RollSegment`): `requires_persistence` decides whether acknowledging waits for disk sync
   (`core/partitions/src/iggy_partition/persistence_state.rs:1291-1302`). `RetireSession` and
   lifecycle ops always wait (`[released]`), as do `StateMachineCommand` and `RollSegment`
   (`[master]`). Sends and offset mutations wait only when their topic policy is `persisted`
   (`[released]`). When waiting, the writer optionally coalesces for
   `wal_group_commit_delay_micros`, then runs `PartitionPrepareJournal::sync`: parallel segment
   and WAL syncs followed by an in-place 4096-byte `frontier` write and `fdatasync`
   (`core/journal/src/partition_journal.rs:1111-1135`, `core/server/config.toml:1317-1327`).
   Multi-replica `PrepareOk` checks `persistence.is_durable` and `certified_log_view`
   (`core/partitions/src/iggy_partition/persistence_state.rs:1405-1418`).
4. **Commit and materialization** (`[released]`): After commit, `should_persist_messages`
   flushes batches to `.log` and `.index` at `1024` messages, `1 MiB` bytes, a `1 GiB` active
   segment, or `1024` control ops
   (`core/partitions/src/iggy_partition/materialization.rs:124-142`,
   `core/common/src/types/options/mod.rs:179-190`). Solo `persisted` topics force flush before
   replying via `commit_flush_due` (named on master; same check inline in `0.10.0`;
   `core/partitions/src/iggy_partition/commits.rs:744-751`). On WAL-backed partitions,
   committed offsets write their 16-byte file in place without per-write `fsync` before
   `publish_pending_commit` and `deliver_commit_replies` reply, syncing at checkpoints
   (`core/partitions/src/iggy_partition/commits.rs:105-142`,
   `core/partitions/src/iggy_partition/consumer_offsets.rs:438-439`,
   `core/partitions/src/iggy_partition/io_work.rs:1844-1848`).
5. **Clean shutdown and unacknowledged paths** (`[released]`): A graceful stop calls
   `begin_shutdown_io`, driving `PartitionShutdownPhase::Flush` and `flush_committed_messages`
   to flush committed messages regardless of batch thresholds, provided shutdown finishes and
   I/O succeeds (`core/shard/src/router.rs:1015`,
   `core/partitions/src/iggy_partition/io_work.rs:1679-1688`,
   `core/partitions/src/iggy_partition/materialization.rs:74-122`,
   `docs/server/durability.mdx:72`). A `SIGKILL` or expired grace period acts as a crash
   (`docs/server/durability.mdx:72`). HTTP `?ack=none` returns HTTP `202` and
   `Iggy-Durability: none` upon local accept, and poll `auto_commit` writes offsets
   asynchronously after the poll succeeds (`core/server/src/http/handlers.rs:1955-2045`,
   `docs/server/durability.mdx:82-87`).

### What an acknowledged write survives

The table below describes acknowledged `Quorum` partition operations with no later retention or
deletion.

| Policy or surface | Ack waits for | Solo crash or power loss | Cluster power loss | Status |
| :--- | :--- | :--- | :--- | :--- |
| `durability = replicated` (default) | VSR commit; WAL and segment I/O may stay queued (`docs/server/durability.mdx:33`) | Can lose writes (clean stop flushes) | Survives while enough peers keep history; quorum restart can lose tail or stall view change | `[released]` |
| `durability = persisted` | Quorum WAL, segment, and `frontier` `fdatasync`; solo also flushes (`core/journal/src/partition_journal.rs:1111-1135`) | Survives if storage honors sync | Survives full-cluster power loss if durable copies stay intact and storage honors sync | `[released]` |
| `consumer_offset_durability = replicated` (default) | VSR commit and unsynced offset write; WAL sync not awaited (`core/partitions/src/iggy_partition/commits.rs:105-142`) | Power loss can lose unsynced writes (pre-reply write enters page cache) | Survives while enough peers keep history; quorum restart can lose tail or stall view change | `[released]` |
| `consumer_offset_durability = persisted` | Quorum WAL and `frontier` `fdatasync` before ack (`core/partitions/src/iggy_partition/persistence_state.rs:1297-1299`) | Survives if storage honors sync | Survives full-cluster power loss if durable copies stay intact and storage honors sync | `[released]` |
| HTTP `?ack=none` or poll `auto_commit` | Local accept (`?ack=none`) or async submit (`auto_commit`) (`docs/server/durability.mdx:82-87`) | Can lose | Can lose | `[released]` |

On a single-replica partition, a consumer-offset store or delete carrying `AckLevel::NoAck`
bypasses VSR and the WAL, applies locally, and replies after an unsynced offset file write and
directory sync—even under `persisted` (`[released]`, with geo exceptions on `[master]`;
`core/binary_protocol/src/primitives/ack_level.rs:20-38`,
`core/partitions/src/iggy_partition/requests.rs:1506-1528`,
`core/partitions/src/iggy_partition/offset_commits.rs:380-405`,
`core/partitions/src/iggy_partition/consumer_offsets.rs:438-439`). `Quorum` is the default wire
byte, and searches across `core/sdk`, `core/common`, and `core/server` found no non-test caller
building `AckLevel::NoAck`.

Iggy's replication quorum is not a strict majority for every group size (`[released]`): two
replicas require both, while other sizes `n` use `min(ceil(n / 2), 3)` (2 of 4, 3 of 6) for
replication and `n - replication_quorum + 1` for view changes
(`docs/clustering/durability.mdx:21-32`). Under `replicated`, a quorum restarting together can
lose every copy of an acknowledged op (`docs/clustering/durability.mdx:40-42`). If a replica
reports that commit point and none holds the prepare, the partition stalls at `undecided_op`
with no operator override (`docs/clustering/durability.mdx:42-44`). Under `persisted`,
power-loss survival requires intact copies and storage that honors synchronization
(`docs/server/durability.mdx:67`, `docs/clustering/durability.mdx:66`).

### Key durability configuration options

| Option | Scope | Default | Role and bounds | Status |
| :--- | :--- | :--- | :--- | :--- |
| `durability`, `consumer_offset_durability` | Topic (create-only) | `replicated` | Selects `replicated` or `persisted`; removed `enforce_fsync` fails boot (`core/server/src/boot/recovery.rs:226-256`) | `[released]` |
| `[partition] disk_io` | Server | `buffered` | `direct` uses `O_DIRECT` (6.5+ probe) for segment bodies and both partition WAL data files only; indexes, frontiers, and metadata stay buffered (`core/server_common/src/disk_io.rs:63-326`, `core/server/config.toml:1329-1333`) | `[master]` |
| `[partition] wal_bytes_max` | Server | `256 MiB` | Partition WAL budget (`128 MiB + 8 KiB` to `4 GiB`), including referenced bodies (`core/journal/src/partition_journal.rs:55-59`, `core/server/config.toml:1309`) | `[released]` |
| `[partition] wal_group_commit_delay_micros` | Server | `0` | Optional sync coalescing up to 10 ms; skipped when idle (`core/server/config.toml:1317-1327`) | `[released]` |
| `[partition] offset_reservation_lease` | Server | `65_536` | Superblock offset block (`1` to `16_777_216`) on solo partitions (`core/configs/src/server_config/partition.rs:110-115`, `core/server/config.toml:1390`) | `[released]` |
| `[metadata] journal_slots` | Server | `65_536` (`1024` in `0.10.0`) | Metadata WAL ring: at least `4 * max(64, prepare_queue_depth)`, at most `1_048_576` (`core/configs/src/server_config/metadata.rs:65-85`, `core/configs/src/server_config/metadata.rs:206-213`) | `[master]` |
| `[node] free_space_reserve` | Server | `1 GiB` | `0` disables; refuses sends with error `4109` / HTTP `507` below reserve (`core/server/config.toml:2317-2338`) | `[master]` |

Checkpoint and reload-budget tuning keys live in `core/server/config.toml:1455-1482`.

## Handling write and sync failures

Iggy does not stop the process on every disk error. On the metadata WAL, a failed append whose
consensus claim rolls back cleanly keeps the server running, while an unrollable claim or
poisoned journal exits the process; by contrast, any partition WAL, commit, or checkpoint
failure latches a fatal partition error and stops the server, and persistent superblock write
failures fence requests before exiting.

### Metadata write-ahead log failures

Error handling during `PrepareJournal::append` changed between `server-0.10.0` and master:

- **In `server-0.10.0`** (`[released]`): `PrepareJournal` carries a `poisoned` flag set by
  rewrite paths and checked at `append` entry, but `append` runs only `write_append` and
  `fsync`. A failed append neither truncates unsynced bytes nor poisons the WAL. `on_replicate`
  rolls back the primary's consensus claim: a clean rollback (`Unwound` or `NotPreAdvanced`)
  returns `Canceled` and keeps the server up, while a refused rollback exits `2`.
- **On master** (`[master]`): `PrepareJournal::append` arms `InterruptedIoGuard` before writing
  so a dropped future or failure below a later append poisons the journal
  (`core/journal/src/prepare_journal.rs:549`, `core/journal/src/prepare_journal.rs:1631-1659`).
  On an `fsync` error, `undo_append` truncates back to `offset` if no later append arrived, and
  poisons the journal if a later append landed or truncate fails
  (`core/journal/src/prepare_journal.rs:1380-1395`). `hand_back_failed_append` checks poison
  first (`stop_on_poisoned_journal`, exit `5`), before rolling back the pipeline claim
  (`core/metadata/src/impls/metadata/plane.rs:729-746`). If not poisoned, a clean rollback
  still returns `Canceled` and keeps the server up, while a refused rollback exits `2`
  (`core/metadata/src/impls/metadata/plane.rs:757-771`).

### Partition WAL, commit, and checkpoint failures

The append, sync, and frontier paths of `PartitionPrepareJournal` set `self.poisoned = true`
across I/O and clear it only on success (`[released]`;
`core/journal/src/partition_journal.rs:1116-1121`). By contrast, `cleanup_obsolete` unlinks old
WAL generations off the append path, warns on failure, and never poisons the journal
(`[released]`; `core/journal/src/partition_journal.rs:1816-1839`).

Any WAL, commit (`fence_failed_commit`), or checkpoint failure latches
`self.fatal = Some(FatalCommit)` (`[released]`;
`core/partitions/src/iggy_partition/commits.rs:781-793`,
`core/partitions/src/iggy_partition/persistence_state.rs:787-835`). `refuses_requests()` then
denies client requests for that partition
(`core/partitions/src/iggy_partition/requests.rs:191-202`). The shard pump returns
`Some(FatalCommit)` and flips the shutdown flag so sibling shards flush healthy partitions
before `await_pump_drain` exits with `ServerError::ShardFatal`
(`core/server/src/boot/mod.rs:1938-1953`, `core/server/src/boot/threads.rs:807-855`).

### Superblock failures

Opening a superblock with one unreadable slot sets `self.degraded = true` and refuses all later
`write` calls (`[released]`; `core/journal/src/superblock.rs:253-273`). That stops a stale slot
from receiving a higher sequence number over the only evidence of newer state. Runtime write
failures keep `needs_superblock_persist()` set and fence partition requests until writes
succeed or exit code `3` triggers (`[released]`;
`core/partitions/src/iggy_partition/requests.rs:201`, `core/shard/src/ticks.rs:944`).

### Process exit codes (`FatalReason`)

| Exit code | Variant | Trigger | Status |
| :--- | :--- | :--- | :--- |
| `2` | `UnreconcilableLogFrontier` | Failed metadata append whose claim cannot roll back, or invalid committed state during apply (`core/server_common/src/fatal.rs:30-35`, `core/metadata/src/impls/metadata/plane.rs:766-770`, `core/metadata/src/impls/metadata.rs:1606-1612`, `core/metadata/src/impls/metadata.rs:1697-1700`) | `[released]` |
| `3` | `SuperblockWedged` | Superblock stays unwritable past the fail-stop window (`core/server_common/src/fatal.rs:36-41`, `core/shard/src/metadata_ticks.rs:575`) | `[released]` |
| `4` | `DescriptorsExhausted` | `EMFILE` or `ENFILE` exhaustion; stops after shutdown flushes healthy shards (`core/server_common/src/fatal.rs:42-48`, `core/server/src/main.rs:165-176`) | `[released]` |
| `5` | `MetadataJournalPoisoned` | Metadata WAL poisoned by a rewrite stopped after rename, failed rollback truncate, dropped I/O, or gap below a later append (`core/server_common/src/fatal.rs:49-53`, `core/journal/src/lib.rs:206-216`) | `[master]` |

## Startup recovery and tail verification

At boot, Iggy validates the storage directory, recovers shard 0's metadata catalog first, and
loads partitions on their owning shards before opening client listeners. When recovery finds
damage, it separates incomplete crash tails from interior corruption that might hide committed
loss.

### Boot order

1. **Preflight and directories**: `--storage-preflight` invokes `storage_preflight` read-only
   and prints an `IGGY_PREFLIGHT` report without mutating disk (`[master]`;
   `core/server/src/main.rs:183-195`, `core/server/src/boot/storage_preflight.rs:48-140`).
   Normal boot calls `prepare_runtime_dirs` to check `storage-format` (unless `--fresh` wipes
   contents inside the directory inode, `[master]`, `core/server/src/boot/fresh.rs:25-70`),
   probe `disk_io` (`[master]`), sync `storage-format`, and create directories
   (`core/server/src/boot/mod.rs:257-309`).
2. **Metadata recovery on shard 0**: Shard 0 checks `storage.identity` (`[master]`;
   `core/server/src/storage_identity.rs:101-133`) and calls `recover`
   (`core/server/src/boot/mod.rs:1009-1022`, `core/metadata/src/impls/recovery.rs:873-1019`).
   It loads `snapshot.bin` and listed `streams-*.seg` files (`[master]`;
   `core/metadata/src/impls/metadata/segments.rs:49-80`), restores `ClientTable`, opens
   `PingPongSuperblock`, and runs `verify_checkpoint_pairing` (`[released]`). Pairing refuses
   boot if `superblock.checkpoint_op` exceeds the snapshot or checksums disagree, while
   accepting a lagging superblock (`core/metadata/src/impls/recovery.rs:924-931`,
   `core/metadata/src/impls/recovery.rs:1923-1938`). Recovery deletes unlisted segments,
   truncates a provable torn WAL tail, drops unproven views (`recover_history`), and replays
   `replay_prefix` (`[released]`; `core/metadata/src/impls/recovery.rs:653-683`,
   `core/metadata/src/impls/recovery.rs:943-1003`). Listeners wait behind `BootstrapBarrier`
   until every shard loads partitions (`core/server/src/boot/mod.rs:1020-1093`). Uncommitted
   metadata tails wait behind a read `recovery_barrier` and are re-pipelined if shard 0 resumes
   as primary; comments note reads return retryable HTTP 503 on timeout
   (`core/server/src/boot/recovery.rs:951-956`, `core/server/src/boot/recovery.rs:1107-1134`).
3. **Partition recovery on owning shards**: `build_shard_for_thread` refuses topics with
   removed `enforce_fsync = true` (`[released]`; `core/server/src/boot/recovery.rs:226-256`).
   `load_partition_or_fence` rolls back interrupted transfers, checks retirement fences and
   `created_revision`, and opens the partition WALs, merging `data` and `commands` on master
   (`core/server/src/partition_helpers.rs:389-502`,
   `core/partitions/src/persistence/recovery.rs:75-149`). It restores `IRP2`, runs three-pass
   segment recovery, replays WAL prepares, re-anchors solo `replicated` tails above
   `offset_reserved`, and clamps consumer offsets (`[released]`;
   `core/server/src/partition_helpers/recovery.rs:81-310`).
4. **Restarted-node voter probe**: In `server-0.10.0`, a restarted cluster replica also boots
   into `Status::Recovering` to probe for the live primary's `StartView`
   (`JoinMode::ProbeAsBackup`), and falls back to an election if probes go unanswered
   (`[released]`; `docs/server/upgrading.mdx:124`). On master, boot instead calls
   `require_recovery_view` on metadata and `fence_restarted_copy` on restarted partitions
   (`[master]`; `core/server/src/boot/recovery.rs:1075-1077`,
   `core/partitions/src/iggy_partition/persistence_state.rs:629-636`). `begin_view_probe` sets
   `Status::Recovering`, blocking votes and prepare acknowledgements
   (`core/consensus/src/impls/construction.rs:1169-1177`,
   `core/consensus/src/impls/view_change.rs:57-59`,
   `core/consensus/src/impls/view_change.rs:430-455`). The node probes peers and binds its view
   only once every other non-waived voter answers, ruling out a newer view that a stale
   checksum-valid disk forgot (`core/shard/src/vsr_dispatch.rs:348-364`,
   `core/consensus/src/impls/construction.rs:1378-1384`, `docs/server/upgrading.mdx:118-125`).
   Metadata finishes before partitions open, so in a three-node cluster with one node down,
   restarting a second node blocks quorum until the first returns or is retired
   (`docs/server/upgrading.mdx:120-124`).

### Torn tails, interior corruption, and refusal policy

- **Metadata WAL** (`[released]`): `repairable_tail_len` truncates at `pos` only if
  `find_complete_entry` finds no valid entry after `pos` and trailing bytes are at most 64 MiB
  (`core/journal/src/prepare_journal/scan_tail.rs:95-120`). That bound relies on single-entry
  `append` plus `fsync`; mid-file corruption refuses boot
  (`core/journal/src/prepare_journal.rs:1606-1620`).
- **Partition WAL**: In `server-0.10.0`, when both frontier slots verify, `open` truncates the
  data file silently to the published length without walking the tail, dropping every record
  past the frontier; only when a frontier slot fails to verify does it walk the tail, and any
  bad record then refuses the open (`[released]`; that the silent truncation can drop
  acknowledged `replicated` writes is inference, as the release comment discusses barriers
  only). On master, `recover_unpublished_tail` also walks past an intact frontier
  (`lost_publication` is false), keeps verified records under a certified view with owned
  segment storage, and discards the rest with a warning (`[master]`;
  `core/journal/src/partition_journal.rs:1614-1685`). The pin comment notes those discarded
  records can include acknowledged writes of a `replicated` group
  (`core/journal/src/partition_journal.rs:1673-1674`). When `lost_publication` is true, opening
  the WAL still returns an error on damage or excess bounds
  (`core/journal/src/partition_journal.rs:1625-1627`,
  `core/journal/src/partition_journal.rs:1642-1645`).
- **Message segments and indexes** (`[released]`): Pass A walks `.log` files read-only and
  stages 64 KiB-stride indexes in `.staging`; pass B verifies chain continuity; pass C
  truncates torn tails and renames staged indexes
  (`core/partitions/src/segment_recovery.rs:851-864`). On undecodable residue,
  `FileScanner::probe_for_survivor` scans under a residue-proportional budget
  (`core/partitions/src/segment_recovery.rs:138-154`,
  `core/partitions/src/segment_recovery/file_scanner.rs:182-243`). Only `NoSurvivor` truncates;
  surviving batches refuse with `InteriorDamage`, budget exhaustion refuses with
  `UnverifiedResidue`, and mismatched batches refuse with `OffsetDiscontinuity` or
  `ForeignBatch` (`core/partitions/src/segment_recovery.rs:238-331`). Under `persisted`, an
  index more than one entry past `.log` refuses with `FsyncedLogLoss`
  (`core/partitions/src/segment_recovery.rs:116`,
  `core/partitions/src/segment_recovery.rs:332-350`).
- **Node-fatal versus partition-scoped refusal** (`[released]`): Metadata errors, corrupt
  metadata superblocks, and transient I/O failures abort boot
  (`core/metadata/src/impls/recovery.rs:450-511`,
  `core/partitions/src/segment_recovery.rs:668-675`). An unreadable partition superblock
  instead tombstones only that partition in place while the server boots
  (`core/server/src/partition_helpers.rs:945-963`). Structural `PartitionRecoveryRefusal`
  errors also stay partition-scoped: with peers, Iggy fences, quarantines files to
  `<dir>.fenced.<n>`, and rebuilds empty to rejoin
  (`core/server/src/partition_helpers.rs:902-925`,
  `core/server/src/partition_helpers.rs:1065-1085`). On a solo node, Iggy rebuilds empty only
  for a `Hole` or `EmptyNonTailSegment` with zero recoverable bytes, and tombstones every other
  refusal unrouted with files intact (`core/server/src/partition_helpers.rs:1006-1017`).

## Checkpoints and log trimming

Checkpoints persist replacement snapshots or materialized segment state so older WAL records
can be trimmed. Both planes enforce one order: sync replacement state first, advance the
superblock or frontier second, and trim the WAL last.

### Metadata checkpoints

A background checkpoint starts on shard 0 once committed ops past the last superblock
checkpoint reach half of `journal_slots` (`32_768` ops default, `[master]`;
`core/metadata/src/impls/metadata.rs:166`,
`core/metadata/src/impls/metadata/checkpoints.rs:194-204`). A synchronous forced fallback runs
at remaining capacity `max(64, prepare_queue_depth)` (`[released]`;
`core/configs/src/server_config/metadata.rs:38-45`,
`core/configs/src/server_config/metadata.rs:168-174`).

On master, `StampedSlab` tracks each stream's last-write op so checkpoints write only changed
streams into one new numbered `streams-{id:016x}.seg` file (`id` is the segment file ID, not a
stream ID) and update `snapshot.bin` (`[master]`;
`core/metadata/src/stm/stamped_slab.rs:18-54`, `core/metadata/src/stm/segment.rs:70-80`,
`core/metadata/src/stm/segment.rs:112-115`, `docs/server/storage-engine.mdx:218`). A background
merge combines newest runs geometrically (`first_merge_input`), or merges every file once index
entries exceed twice the live stream count (`merge_takes_every_file`, `[master]`;
`core/metadata/src/stm/segment.rs:65-125`,
`core/metadata/src/impls/metadata/checkpoints.rs:257-260`). Files write atomically via `.tmp`,
checksum trailer, `sync_all`, `rename`, and directory sync
(`core/metadata/src/impls/metadata/snapshot_io.rs:182-246`). `persist_checkpoint` writes
segments and `snapshot.bin`, updates `PingPongSuperblock`, and then drains the WAL below
`checkpoint_op` unless an active transfer offer needs that tail (`[released]` for ordering and
drain, `[master]` for segments; `core/metadata/src/impls/metadata/checkpoints.rs:237-250`,
`core/metadata/src/impls/metadata/checkpoints.rs:421-470`).

### Partition checkpoints

Partition checkpoints fire on `wal_bytes_max` (`256 MiB`) or `CHECKPOINT_DIRTY_FILES_MAX`
(`1024`, `[released]`; `core/partitions/src/persistence.rs:66`). Master adds idle and max
delays (`30 s` and `5 min`), a node-wide reload budget (`4 GiB`), and graceful-shutdown
checkpoints capped at half of `sharding.shutdown_drain_timeout` (`[master]`;
`core/server/config.toml:1455-1482`,
`core/partitions/src/iggy_partition/checkpoint_policy.rs:126-335`). Shards cap concurrent
partition checkpoints at 64 (`core/server/config.toml:1460`).

```mermaid
stateDiagram-v2
    [*] --> Receipts: through_op = commit_min
    Receipts --> Flush: write receipts-{op}.checkpoint atomically
    Flush --> Index: materialize buffered batches into .log and .index
    Index --> Enqueue: fsync active .index handle
    Enqueue --> Wal: sync dirty .log, .index, offsets, and dirs; publish frontier; trim WAL
    Wal --> Reclaim: persistence.checkpoint_op() reaches through_op
    Reclaim --> [*]: unlink obsolete receipts-*.checkpoint files
```

`drive_checkpoint_io` makes `IRP2`, segments, indexes, and dirty offset files durable before
advancing the frontier and queuing old WAL generations for unlink (`[released]`;
`core/partitions/src/iggy_partition/persistence_state.rs:868-1008`).

## State restoration across restarts

After a restart, Iggy restores catalog IDs, message offsets, retry tables, producer
deduplication state, consumer offsets, and group assignments from durable files. Connections,
read watermarks, and consumer-group liveness leases are volatile, so clients reconnect and
renew memberships after boot.

| State category | Persistence | How it restores | Status |
| :--- | :--- | :--- | :--- |
| Stream, topic, user IDs | Durable | `IdSlab<T>` rebuilds an ordered free set from occupied slots and picks the lowest free key (`core/metadata/src/stm/id_slab.rs:18-90`) | `[released]` |
| Group IDs, incarnations | Durable | Monotonic `next_consumer_group_id` and monotonic `created_revision` and `created_op` (`core/metadata/src/stm/consumer_group.rs:24-27`, `core/metadata/src/stm/stream.rs:162-195`) | `[released]` |
| Message offsets | Durable | Restored from `IRP2`, segments, and WAL; solo partitions re-anchor above `offset_reserved` (`core/partitions/src/state_transfer.rs:727-735`, `core/server/src/partition_helpers/recovery.rs:293-301`) | `[released]` |
| Sessions, retry table | Durable | `ClientTable` (`ICT6`) restores sessions, epochs, bind verifiers, watermarks, and replies; `IRP2` keeps dedup windows (`core/consensus/src/client_table.rs:154-308`, `core/partitions/src/state_transfer.rs:748-751`) | `[master]` (`ICT5` in `0.10.0`) |
| Idempotent producers | Durable | `ProducerTable` in `IRP2` keeps up to 4096 producers, epochs, last 5 batches, and 24-hour expiry (`core/partitions/src/producer_state.rs:35-68`) | `[released]` |
| Consumer offsets | Durable | Loaded from 16-byte files, `emptied_at`, WAL, and `IRP2`, then clamped to partition bounds (`core/partitions/src/offset_recovery.rs:48-150`, `core/server/src/partition_helpers/recovery.rs:303-310`) | `[released]` |
| Group membership | Durable | Members, generation, assignments, and pending ownership from metadata; installed owners from `IRP2` and WAL (`core/metadata/src/stm/consumer_group.rs:64-175`, `core/partitions/src/state_transfer.rs:752-758`) | `[released]` |
| Group liveness leases | Volatile | Cleared on boot or view change; recovered members get a fresh 36-second default window before `Logout` (`core/server/src/consumer_group/lease.rs:229-260`, `core/configs/src/common/server.rs:110-125`) | `[released]` |
| Personal access tokens | Durable | Stored with absolute expiry; `personal_access_token_cleaner` proposes replicated deletes every minute (`core/server/src/personal_access_token_cleaner.rs:41-137`) | `[released]` |
| Connections, watermarks | Volatile | `SessionManager` starts empty; clients reconnect and re-bind via `bind_verifier` (`core/server/src/session_manager.rs:119-173`, `core/consensus/src/client_table.rs:128-142`) | `[released]` |

Three restoration behaviors directly affect clients:

- **ID reuse versus non-reuse** (`[released]`): `IdSlab<T>` does not use a LIFO free list
  because deletion order would diverge after reloading a snapshot
  (`core/metadata/src/stm/id_slab.rs:18-90`). Rebuilding a `BTreeSet` keeps live and restarted
  ID picks identical, so stream, topic, and user IDs can reuse after deletion, whereas
  `next_consumer_group_id` and `created_revision` never reuse
  (`core/metadata/src/stm/consumer_group.rs:24-27`, `core/metadata/src/stm/stream.rs:169-173`).
- **Volatile liveness grace window** (`[released]`): `ConsumerGroupLiveness::observe_view`
  clears local `Instant` deadlines on boot or view change
  (`core/server/src/consumer_group/lease.rs:229-260`). Recovered members start with a fresh
  `1.2 * heartbeat.interval` (`36 s` default) window before unrenewed members are logged out
  (`core/configs/src/common/server.rs:110-125`).
- **Corrupt offset files** (`[released]`): Recovery unlinks corrupt offset files or tracks them
  in `stranded_ids` instead of halting boot, and clamps offsets past partition end
  (`core/partitions/src/offset_recovery.rs:48-150`,
  `core/server/src/partition_helpers/recovery.rs:303-310`).

## Replay determinism: time and randomness

Every replica and post-crash replay must compute identical state from the same log. Iggy bars
clock and allocator nondeterminism inside state-machine application and moves timestamping and
randomness ahead of consensus so the log records resolved values.

- **Pure application** (`[released]`): `StateHandler::apply` takes
  `(state, command, timestamp)` and forbids calling `IggyTimestamp::now()` or depending on
  allocator reads (`core/metadata/src/stm/mod.rs:176-192`).
- **Primary-stamped timestamps** (`[released]`): `Clock` wraps `IggySystemClock` in production
  and simulated clocks in tests (`core/clock/src/lib.rs:25-34`). Only the primary reads
  `self.clock.realtime()` in `next_monotonic_timestamp`, returning
  `now.max(prev.saturating_add(1))` in microseconds
  (`core/consensus/src/impls/state.rs:1134-1147`). That stamp enters `PrepareHeader.timestamp`,
  sets `BatchHeader.base_timestamp`, and drives `ProducerTable::expire`'s 24-hour window
  identically everywhere (`core/partitions/src/iggy_partition/io_work.rs:101-116`,
  `core/partitions/src/producer_state.rs:42-45`).
- **Monotonic floor across restarts** (`[released]` for WAL head, `[master]` for segments):
  Backups and recovery lift `last_timestamp` from the WAL head via `observe_prepare_timestamp`
  (`[released]`; `core/consensus/src/impls/state.rs:1172-1176`,
  `core/server/src/boot/recovery.rs:1102-1105`). On master, partitions also call
  `observe_restored_timestamp` to include journal and segment `max_timestamp` values
  (`[master]`; `core/partitions/src/iggy_partition/persistence_state.rs:556-571`).
- **Clocks outside replay** (`[released]`): Background expiry loops for tokens, group liveness,
  and segments read local time only to propose replicated operations
  (`core/server/src/personal_access_token_cleaner.rs:90-123`,
  `core/server/src/consumer_group/liveness.rs:88-90`,
  `core/server/src/segment_cleaner.rs:102-225`). Non-tiered local retention runs per replica.
- **Pre-consensus randomness** (`[released]`): Rewriters resolve random outputs before
  consensus: Argon2 password hashing (`core/server/src/users.rs:20-27`,
  `core/server/src/users.rs:91-141`), token minting and BLAKE3 hashing
  (`core/server/src/pat.rs:83-132`), and stream encryption key generation and wrapping
  (`core/server/src/stream_keys.rs:44-153`). Ephemeral boot incarnations and transfer nonces
  never enter the log (`core/server/src/boot/recovery.rs:1041-1046`,
  `core/partitions/src/state_transfer.rs:198-200`).
- **No forward clock upper bound** (`[released]`): `next_monotonic_timestamp` enforces only a
  floor. Without peer-clock clamping, a runaway primary clock lifts `last_timestamp` on backups
  at `on_replicate` (before commit), skewing `created_at`, retention, and token expiry across
  view changes (`core/consensus/src/impls/state.rs:1123-1133`,
  `core/consensus/src/impls/state.rs:1166-1171`).

## Retention, deletion, compaction, and tiered storage

Iggy reclaims disk space by deleting sealed segments once they expire or exceed a topic's byte
limit, stopping at the lowest committed consumer offset when one exists except for locally
evicted tiered copies. Key-based compaction was not found, and RFC 1 tiered storage archives
segments to object storage on master behind a disabled-by-default setting.

### Retention and deletion

`run_segment_cleaner` (enabled by default, 1-minute interval) enforces `message_expiry` and
`max_topic_size`, dividing the byte limit across partitions with a one-segment floor
(`[released]`; `core/server/src/segment_cleaner.rs:70-149`, `core/server/config.toml:29-35`).
Non-tiered replicas delete their oldest sealed segments locally via `clean_expired_segments`
(`[released]`), and master adds `Operation::RollSegment` to seal expired active segments at one
shared offset even when producers stop (`[master]`; `core/server/src/segment_cleaner.rs:220`,
`core/server/src/segment_cleaner.rs:449`).

In `server-0.10.0`, segment retention and `DeleteSegments` stop at `min_committed_offset()`
across standalone consumers and groups, with no barrier when none are committed (`[released]`;
`core/partitions/src/iggy_partition/segments.rs:497-510`). Master modifies that barrier in two
ways:

- Local eviction of a segment with a tiered long-term-log copy skips `min_committed_offset()`
  (`!self.holds_a_local_copy(segment)`), because lagging consumers read it remotely
  (`[master]`; `core/partitions/src/iggy_partition/segments.rs:971-979`).
- External groups never hold retention except `geo_link` peer groups, which hold retention up
  to `LinkHoldCap` (`[master]`; `core/partitions/src/iggy_partition/segments.rs:584-623`).

Explicit `DeleteSegments` (`[released]`), tiered retention, and `geo_link` origins (`[master]`)
commit monotonic `Partition.deleted_up_to_offset` (plus `first_offset_deleted`) via
`TruncatePartition` (`core/metadata/src/stm/stream.rs:179-220`,
`core/server/src/segment_cleaner.rs:20-34`).

### Log compaction

Key-based log compaction was **not found**. Searches across core crates, docs, and RFCs for
`compaction`, `log_compact`, `compact_segment`, `compact_by_key`, and `tombstone` found no
key-compaction code. Matches were limited to WAL compaction
(`core/metadata/src/impls/metadata.rs:950`, `core/upgrade/src/journal.rs:893`), Linux memory
compaction (`docs/server/cpu-placement.mdx:623`), geo and partition tombstones
(`core/object_store/src/topic.rs:26-87`), a remark motivating partition state machines
(`rfcs/rfc-1-tiered-storage.md:357`), and an out-of-scope note
(`rfcs/rfc-1-tiered-storage.md:1027`).

### Tiered storage and RFC 1 status

RFC 1 (`rfcs/rfc-1-tiered-storage.md:9-20`) is absent from `server-0.10.0` and largely built on
master, gated by `[tiered_storage] backend` (default `none`;
`core/configs/src/server_config/tiered_storage.rs:104-117`,
`core/configs/src/server_config/tiered_storage.rs:246-248`).

| RFC 1 component | Implementation state at pin `9dd8a454f` | Status |
| :--- | :--- | :--- |
| Object store backends | `S3Store`, `GcsStore`, `FsStore`, `MockS3Store`, wired via `preflight` (`core/object_store/src/s3/mod.rs:123`, `core/server/src/tiered_storage.rs:131-153`) | `[master]` |
| Store identity fence | `StoreIdentity` (`{prefix}/meta/identity`) and `IdentityChecker` gate uploads, eviction, and deletes (`core/object_store/src/identity.rs:46`, `core/server/src/segment_cleaner.rs:159-168`) | `[master]` |
| `TieredFloor` | `MachineId(1)` commits `AdvanceTieredFloor` with offset range and BLAKE3 hash (`core/partitions/src/tiered_floor.rs:46-140`) | `[master]` |
| Local `remote.chain` | `IGGYCHN1` records fsynced before `.log` unlink; active, WAL-tail, and checkpoint segments stay pinned (`core/partitions/src/segment_chain.rs:57-93`, `core/partitions/src/iggy_partition/segments.rs:971-989`) | `[master]` |
| Remote `manifest.bin` | `IGGYMAN2` conditional-put manifest fenced by `(cluster_uid, configuration_epoch, view)` (`core/object_store/src/manifest.rs:56-129`) | `[master]` |
| Read cache, `TierService` | Per-shard `ReadCache`, readahead, and isolated job classes (`core/configs/src/server_config/tiered_storage.rs:378-508`, `core/server/src/tiered_storage.rs:46-55`) | `[master]` |
| Orphan sweep, verify | `OrphanSweep` and `VerifyBegin` maintenance alongside `free_space_reserve` (`core/server/src/orphan_sweep.rs:68`, `core/partitions/src/segment_verify.rs:270`) | `[master]` |
| Fresh, long-term logs | Beyond RFC 1: `LongTermLog` (`MachineId(2)`) rewrites placed batches into partition long-term segments (`core/partitions/src/long_term.rs:18-85`) | `[master]` |
| Pending RFC 1 work | Azure Blob provider, fault-injecting `sim` store with simulator scenarios, and load-tested defaults (`rfcs/rfc-1-tiered-storage.md:815-817`, `core/object_store/src/store.rs:48`) | `[documented]` |
| Rehydration | Listed as out of scope in RFC 1; enabling tiering is currently one-way (`rfcs/rfc-1-tiered-storage.md:105`, `rfcs/rfc-1-tiered-storage.md:1025-1029`) | `[documented]` |

## Format upgrades and rollback

Iggy guards against binary mismatches with a directory format marker, while master adds
coordinated activation barriers and a standalone upgrade CLI. In-place upgrades from
`server-0.10.0` are refused at the pin.

- **Storage-format validation and takeover** (`[released]` for validation, `[master]` for
  takeover): `validate_storage_format` expects `IGGY-METADATA-SEGMENTS-1\n`
  (`core/server/src/lib.rs:45`, `core/server/src/boot/mod.rs:263-291`). It atomically replaces
  two earlier master markers (`IGGY-REVISION-CHECKSUMS-1\n` and
  `IGGY-TIERED-SEGMENT-CHAIN-2\n`), locking earlier builds out, while refusing `0.10.0`'s
  `IGGY-METADATA-CHANGE-LOG-1\n` and unmarked 0.9 directories
  (`core/server/src/boot/mod.rs:146-157`, `docs/server/storage-engine.mdx:287`).
- **Release compatibility and activation** (`[master]`): `open_bus` advertises
  `RELEASE_COMPATIBILITY` (`core/server/src/boot/mod.rs:1231-1257`), currently empty (`&[]`,
  `core/server/src/release_compatibility.rs:27`), so only identical builds connect.
  `ActivationGroup` barriers coordinate moving metadata and every partition from
  `SOURCE_RELEASE_LEVEL = 1` to `TARGET_RELEASE_LEVEL = 2` (`MachineId(6)`
  `RELEASE_ACTIVATION`), writing snapshot and checkpoint formats `25` and `9` before the
  barrier and `29` and `12` after crossing it (`core/metadata/src/stm/activation.rs:31-120`,
  `core/partitions/src/release_activation.rs:33-58`, `core/upgrade/src/catalog.rs:43-56`).
- **Rolling-restart voter probe**: Earlier releases resumed a restarted node from the live
  primary's `StartView` or fell back to an election if probes went unanswered (`[released]`;
  `docs/server/upgrading.mdx:124`). On master, each restarted node waits for every other voter
  to answer before voting or acknowledging again, so a three-node rolling upgrade must let each
  restarted node finish storage recovery before a second node stops (`[master]`;
  `core/consensus/src/impls/construction.rs:1169-1177`, `docs/server/upgrading.mdx:118-125`).
- **External `iggy-upgrade` CLI and rollback** (`[master]`): An unpublished binary in the
  `iggy-upgrade` crate drives `rolling`, `coordinated_restart`, and `online_transfer` upgrades
  under a locked, checksummed journal (`core/upgrade/Cargo.toml:23`,
  `core/upgrade/src/lib.rs:18-51`, `core/upgrade/src/bin/iggy-upgrade/main.rs:93-121`). Its
  `Rollback` enum models `previous_binary` (rolling before activation), `coordinated_restore`
  from a stopped backup (losing post-backup writes), and `forward_only` after online cutover
  (`core/upgrade/src/matrix.rs:48-85`).

## Single-node mode (cluster disabled)

When `[cluster] enabled = false` (the default), Iggy does not switch to a separate local store.
`resolve_tcp_topology` builds a one-replica group (`SINGLE_NODE_REPLICA_ID = 0`,
`replica_count = 1`, no peers, `is_solo() = true`), so nearly the full consensus and storage
stack still runs (`[released]`; `core/server/config.toml:519`,
`core/server/src/boot/topology.rs:96-98`, `core/server/src/boot/topology.rs:169-185`,
`core/server/src/boot/topology.rs:260-273`).

### Mechanisms that remain active

- **Released** (`[released]`): Metadata recovery (`PrepareJournal`, `PingPongSuperblock`,
  snapshots, `ClientTable`), partition persistence (`PartitionPersistence`, superblocks, `IRP2`
  checkpoints), and the background cleaners (`personal_access_token_cleaner` on shard 0 when
  `enabled` is true; `run_segment_cleaner` when `cleaner_enabled` is true) run without
  clustering, subject to their own settings (`core/server/src/boot/mod.rs:1009-1022`,
  `core/server/src/boot/mod.rs:1629`, `core/server/src/boot/mod.rs:2045`,
  `core/server/src/boot/mod.rs:2169`, `core/server/src/partition_helpers/recovery.rs:276`).
- **Master** (`[master]`): `storage-format` takeover, `storage.identity`, `disk_io = "direct"`,
  `[node] free_space_reserve`, segmented metadata snapshots, and tiered storage also run
  without clustering, subject to their own settings (`core/server/src/boot/mod.rs:262-291`,
  `core/server/src/boot/mod.rs:1786`, `core/server/src/sysinfo_probe.rs:97-126`).

### Single-node-specific rules

- **Contiguous WAL replay and refusals**: `replay_prefix` treats every contiguous
  parent-chained metadata WAL entry as committed (`[released]`;
  `core/metadata/src/impls/recovery.rs:673`). Boot refuses a broken chain with
  `DisconnectedSoloJournal` (`[released]`; `core/metadata/src/impls/recovery.rs:1329-1335`).
  Read-only `--storage-preflight` (`inspect_recovery`) also refuses `SoloCommitGap` when
  `superblock.commit_max` exceeds the replay watermark (`[master]`;
  `core/metadata/src/impls/recovery.rs:778-787`,
  `core/server/src/boot/storage_preflight.rs:74`).
- **Synchronous `persisted` flush** (`[released]`): `commit_flush_due` forces segment flush
  before replying on solo `persisted` topics
  (`core/partitions/src/iggy_partition/commits.rs:744-751`).
- **Local `AckLevel::NoAck` offset path** (`[released]`): On a single replica, consumer-offset
  stores or deletes marked `NoAck` bypass VSR and the WAL (with geo exceptions on `[master]`)
  and reply after an unsynced file write and directory sync
  (`core/partitions/src/iggy_partition/requests.rs:1506-1528`,
  `core/partitions/src/iggy_partition/offset_commits.rs:380-405`).
- **Offset reservation leases** (`[released]`): Solo partitions reserve
  `offset_reservation_lease` (`65_536` default) in `VsrState.offset_reserved` and re-anchor
  `replicated` tails above it on recovery (`core/configs/src/server_config/partition.rs:115`,
  `core/server/config.toml:1385-1397`,
  `core/server/src/partition_helpers/recovery.rs:293-301`).
- **No peer recovery** (`[released]`): Refused non-empty partitions and unreadable singleton
  partition superblocks tombstone in place without deleting files
  (`core/server/src/partition_helpers.rs:970-975`,
  `core/server/src/partition_helpers.rs:1006-1062`). Only a `Hole` or `EmptyNonTailSegment`
  with zero recoverable bytes rebuilds empty.
- **Disabled cluster plumbing**: Replica links stay disabled (`[released]`;
  `core/server/src/boot/topology.rs:46-48`), as do the background peer resolver, the
  every-voter recovery probe, and `--lost-voter` (`[master]`;
  `core/server/src/main.rs:126-129`, `core/server/src/boot/recovery.rs:1075-1077`,
  `core/server/src/boot/topology.rs:305-307`).

## How this differs from pachinko today

Pachinko is a single-process, in-memory queue with no persistence today, whereas Iggy persists
catalog and partition state through two VSR-backed storage planes. The table below contrasts
the two designs at their pinned commits.

| Topic | Iggy (pin `9dd8a454f`) | pachinko (`2ea0c5f`) |
| :--- | :--- | :--- |
| Persistence | Two-plane WALs, superblocks, snapshots, segments, indexes, and checkpoints (`core/metadata/src/impls/recovery.rs:873-1019`, `core/partitions/src/persistence.rs:87-95`) | In-memory only; storage, snapshots, replication, and recovery are excluded (`pachinko:docs/project/purpose-and-scope.md:46-49`, `pachinko:docs/specs/pachinko.allium:22-23`) |
| Data model | Append-only message batches in immutable segments ordered by VSR prepares (`core/binary_protocol/src/consensus/operation.rs:24-192`) | Keyed, ranked records in pockets where a higher rank supersedes in place (`pachinko:docs/project/terminology.md:1-75`, `pachinko:docs/specs/pachinko.allium:52-55`) |
| Concurrency and I/O | Thread-per-shard `compio` runtimes driving async disk I/O directly (`core/server/src/boot/mod.rs:400-410`, `core/journal/src/durable_storage.rs:1-80`) | One owner task holding `Queue`; the core library performs no I/O (`pachinko:docs/project/purpose-and-scope.md:57-60`, `pachinko:docs/explanation/architecture.md:304-318`) |
| Leases across restarts | Group assignments are durable, but liveness leases are volatile and reset on boot (`core/server/src/consumer_group/lease.rs:18-20`, `core/server/src/consumer_group/lease.rs:229-260`) | Leases live in memory today; the future WAL is intended to preserve active leases (`pachinko:docs/specs/pachinko.allium:420-423`) |
| ID non-reuse | `IdSlab` reuses lowest free stream and topic keys; group IDs, `created_revision`, epochs, and solo `offset_reserved` never reuse (`core/metadata/src/stm/consumer_group.rs:24-27`, `core/configs/src/server_config/partition.rs:115`) | Rising `last_lease_id` via `UuidV7LeaseIds` in one run; future WAL inherits strict non-reuse (`pachinko:docs/explanation/architecture.md:183-207`, `pachinko:docs/decisions/0025-caller-contract.md:751-756`) |
| Clock model and floor | Primary clamps wall time monotonically (`next_monotonic_timestamp`); floor restores from WAL head (`[released]`) and segments (`[master]`) (`core/consensus/src/impls/state.rs:1134-1176`, `core/partitions/src/iggy_partition/persistence_state.rs:558-571`) | `SystemClock` anchors once at start behind `queue.latest`; decision 0026 notes persistence must store `queue.latest` (`pachinko:docs/specs/pachinko.allium:443-470`, `pachinko:docs/decisions/0026-clock-model.md:3551-3556`) |
| Fatal errors | `FatalReason` exit codes 2 to 5, WAL poisoning, and partition `FatalCommit` stopping the shard pump (`core/server_common/src/fatal.rs:30-53`, `core/partitions/src/iggy_partition/commits.rs:781-793`) | Any lease-id error stops the owner (`ServeError::LeaseId`; decision 0025 calls it `LeaseIdsExhausted`); waiting pulls get `503 not_ready` or `408 request_timeout` (`pachinko:crates/pachinko/src/error.rs:88-89`, `pachinko:docs/explanation/architecture.md:325-329`, `pachinko:docs/decisions/0025-caller-contract.md:126`) |
| Deduplication | Durable `ClientTable` watermarks and `ProducerTable` (5 batches per producer, 24-hour window) (`core/consensus/src/client_table.rs:154-222`, `core/partitions/src/producer_state.rs:35-68`) | In-place rank superseding per `(pocket, record_key)` with `EqualRank` refusal (`pachinko:docs/specs/pachinko.allium:52-55`, `pachinko:docs/specs/pachinko.allium:541`) |

## Limits Iggy records itself

Iggy's documentation, RFCs, and source comments call out several durability and recovery
limitations at the pin. These entries summarize only limits recorded by Iggy itself.

- **Placeholder compression**: Topic options persist `compression_algorithm` (`none` or
  `gzip`), but `docs/server/storage-engine.mdx:269` records that no disk compression runs.
  Searching all of `core/` for `CompressionAlgorithm::Gzip` matched only enum parsing, tests,
  MCP fields, and topic or geo metadata forwarding (`core/server/src/geo_topics.rs:522`,
  `core/server/src/origin_recovery.rs:1346`).
- **No peer-clock upper bound**: `core/consensus/src/impls/state.rs:1123-1133` and
  `core/consensus/src/impls/state.rs:1166-1171` document that a runaway primary clock lifts
  `last_timestamp` cluster-wide at `on_replicate` before commit, skewing `created_at`,
  retention, and token expiry across view changes.
- **Unpersisted metadata commit watermark**: `core/server/src/boot/recovery.rs:1095-1100`
  contains a `TODO(hubcio)` noting recovery uses the lower-bound `commit` stamped on sent
  prepares rather than persisting `(view, commit_op)` on commit.
- **Non-atomic multi-segment recovery pass C**:
  `core/partitions/src/segment_recovery.rs:861-863` notes pass C truncations and staged-index
  renames are not atomic across segments.
- **Hard-link requirement for offline backups**: `docs/server/storage-engine.mdx:152` states
  stopped-disk backups must preserve hard links between WAL-retained segments and `.log` files.
- **No automatic metadata-loss recovery**: `docs/server/storage-engine.mdx:221-225` and
  `core/server/src/boot/fresh.rs:42-49` state losing the metadata directory or a listed
  `streams-*.seg` file, or running `--fresh` on an admitted node, is outside automatic
  recovery.
- **No in-place upgrade from `0.10.0`**: `RELEASE_COMPATIBILITY` is empty
  (`core/server/src/release_compatibility.rs:27`), and `PREVIOUS_STORAGE_FORMATS` omits
  `0.10.0`'s marker (`core/server/src/boot/mod.rs:154-157`).
- **Pending and out-of-scope RFC 1 items**: `rfcs/rfc-1-tiered-storage.md:815-817` lists the
  Azure provider, fault-injecting `sim` store with simulator scenarios, and load-tested
  defaults as pending. `rfcs/rfc-1-tiered-storage.md:1025-1029` lists rehydration, compression
  at rest, and log compaction as out of scope.
- **Other recorded code TODOs**: Wedged-replica fail-stop
  (`core/metadata/src/impls/metadata.rs:3017`), typed I/O error propagation
  (`core/partitions/src/io.rs:277`), `NoAck` offset batching
  (`core/partitions/src/iggy_partition/offset_commits.rs:419`), and zero-copy reference-WAL
  batch validation (`core/partitions/src/iggy_partition/materialization.rs:558`).

## What this report does not establish

Several questions lie outside static code inspection or belong to sibling reports in this set.
The items below record what was not verified, what contradicted other docs, and what was left
unaudited.

- **No runtime or fault-injection verification**: Nothing in Iggy was compiled or run; every
  crash, power-loss, and recovery claim comes from reading code and docs.
- **Unverified performance claims**: `docs/server/durability.mdx:93` attributes `persisted`
  overhead to hardware, filesystem, batching, and concurrency. `core/bench/README.md:85` claims
  for one cloud-VM run that Linux transparent huge pages raised p99.9 latency about ten times
  due to memory compaction stalls; nothing was measured here.
- **Documentation version contradiction**: `docs/server/durability.mdx:95` links to the
  `server-0.10.0` tag while documenting master-only `disk_io = "direct"`
  (`docs/server/durability.mdx:33`, `docs/server/durability.mdx:70`), whereas `DiskIo`
  (`core/server_common/src/disk_io.rs:63`) is absent from `server-0.10.0`.
- **Sibling report scope**: View changes, elections, repair, and state-transfer streaming
  belong to the runtime report. Simulator fault injection belongs to the testing report, and
  client-side consumer offsets and SDK retries belong to the consumer report.
- **Unaudited subsystems**: Cross-cluster origin recovery
  (`core/server/src/origin_recovery.rs:18-45`) and the supervisor and migration executors
  inside `core/upgrade/src/lib.rs:36-51` were not audited line by line. Whether topic or
  partition deletion checks committed consumer offsets was not verified.
- **Offsets after a process crash**: Under the default `consumer_offset_durability`, the offset
  file is written before the reply but not synced. Whether a process crash alone, without power
  loss, can still lose an acknowledged offset was not traced through recovery.

## Where to look

The table below lists the files in Iggy that hold the durability, recovery, and upgrade code
discussed above. Each entry notes whether its key behavior is on release `0.10.0` or master.

| File (relative to Iggy root) | What it holds |
| :--- | :--- |
| `core/journal/src/prepare_journal.rs` | Metadata WAL append and `fdatasync` (`[released]`), plus `undo_append`, `InterruptedIoGuard`, and append poisoning (`[master]`). |
| `core/journal/src/prepare_journal/scan_tail.rs` | Metadata WAL torn-tail truncation versus mid-file corruption refusal (`[released]`). |
| `core/journal/src/partition_journal.rs` | Partition WAL 4096-byte frames, segment references, parallel sync, `recover_unpublished_tail`, and frontier (`[released]` and `[master]`). |
| `core/journal/src/superblock.rs` | `PingPongSuperblock` atomic replacement, `SBLK` v2 framing, and degraded-slot write refusal (`[released]`). |
| `core/consensus/src/vsr_state.rs` | `VsrState` superblock payload, solo `offset_reserved` (`[released]`), and v3 recovery extension (`[master]`). |
| `core/consensus/src/client_table.rs` | Durable `ClientTable` (`ICT6`), retry watermarks, cached replies, and bind verifiers (`[master]`). |
| `core/consensus/src/impls/state.rs` | `next_monotonic_timestamp`, `observe_prepare_timestamp`, and missing forward clock clamp (`[released]`). |
| `core/metadata/src/impls/recovery.rs` | Metadata boot recovery, snapshot pairing, WAL scan, and solo boot versus preflight checks (`[released]` and `[master]`). |
| `core/metadata/src/impls/metadata/checkpoints.rs` | Metadata checkpoint triggers, segment merges, and strict snapshot-superblock-drain order (`[released]` and `[master]`). |
| `core/metadata/src/stm/id_slab.rs` | Deterministic lowest-free-key arena replacing LIFO slab allocation (`[released]`). |
| `core/partitions/src/iggy_partition/persistence_state.rs` | `requires_persistence`, six-phase `drive_checkpoint_io`, restarted-copy fencing, and `observe_restored_timestamp` (`[released]` and `[master]`). |
| `core/partitions/src/segment_recovery.rs` | Three-pass segment loader, `PartitionRecoveryRefusal`, and `FsyncedLogLoss` (`[released]` and `[master]`). |
| `core/partitions/src/producer_state.rs` | `ProducerTable` idempotent producer deduplication window and prepare-timestamp expiry (`[released]`). |
| `core/server/src/boot/mod.rs` | Boot sequence, `storage-format` validation and takeover, shard handoff, and pump drain (`[released]` and `[master]`). |
| `core/server/src/partition_helpers.rs` | `load_partition_or_fence`, `.fenced.<n>` peer quarantine, and single-node tombstoning (`[released]` and `[master]`). |
| `core/server/src/consumer_group/lease.rs` | Volatile primary-owned consumer-group liveness leases reset on restart or view change (`[released]`). |
| `core/object_store/src/manifest.rs` | `IGGYMAN2` remote partition manifest format and `ManifestWriter` fencing (`[master]`). |
| `core/server/src/release_compatibility.rs` | Shipped `RELEASE_COMPATIBILITY` table (`&[]`) and format-freeze tests (`[master]`). |
