# Storage options and Google Cloud costs for pachinko

This report is for engineers and maintainers choosing durable storage for `pachinko`. It compares
RocksDB with six alternatives (SlateDB, Fjall, a custom command WAL, `redb`, LMDB, and SQLite with
Litestream) and estimates monthly Google Cloud costs on Google Kubernetes Engine (GKE) and Google
Cloud Storage (GCS) at 1,000 and 100,000 events per second.

This report is research only. It makes no decision and changes no code, specification, decision
record, or handbook page. Repository links and facts match branch `quint-spec` at commit `355e0be`
(2026-12-29). Crate versions, upstream features, and Google Cloud list prices come from primary
sources checked on 2026-12-29 and 2026-12-30.

## Key findings

- **RocksDB adds heavy build and operations work in this repository.** RocksDB is C++ code called
  through blocking wrappers. Building it needs a C++17 compiler and `libclang`, which slows
  `pachinko`'s 6-second container build ([`Dockerfile`](../../../Dockerfile),
  [`Cargo.toml`](../../../Cargo.toml)) and complicates its three-platform checks
  ([`deny.toml`](../../../deny.toml)). You also have to build your own GCS backup system.
- **Two Rust-native options fit `pachinko` well.**
  - [SlateDB](https://slatedb.io/) (`0.18.1`, Apache-2.0) runs natively on Tokio and writes
    straight to GCS, so you do not need a separate backup service. It can also write its
    write-ahead log (WAL) to a local Hyperdisk volume while keeping compacted files in GCS.
  - A **custom append-only command WAL with GCS snapshots** gives the highest speed and the
    smallest test surface, as long as the active queue fits in memory (RAM).
- **Fjall (`3.1.13`) is easy to build in Rust, but carries single-maintainer risk.** It uses 100%
  safe Rust and can store large payloads separately from keys. However, one person does most of the
  maintenance, and its core engine is still fixing serious edge-case bugs.
- **`redb` (`5.0.1`) and LMDB (`heed` `0.23.1`) excel at reads and pops, but struggle with
  high-churn queues and GCS backups.** Both are single-file copy-on-write (CoW) B+trees with no
  incremental GCS backup and 4x–6x uncompacted file bloat under churn. `redb` is pure Rust with a
  100% safe API, but relies mainly on one maintainer and blocks writers during compaction
  (`Database::compact`). LMDB is battle-tested C with zero-copy `mmap` reads, but it conflicts with
  two `pachinko` rules: `heed`'s `EnvOpenOptions::open` is `unsafe` (blocked by
  `unsafe_code = "forbid"` in [`Cargo.toml`](../../../Cargo.toml)), and LMDB's OpenLDAP Public
  License (`OLDAP-2.8`) is not in [`deny.toml`](../../../deny.toml).
- **Every storage engine requires two design changes in `pachinko`.** First, the single Tokio owner
  task in [`crates/pachinko/src/actor.rs`](../../../crates/pachinko/src/actor.rs) must group
  multiple commands into one commit instead of syncing one command at a time. Second, `pachinko`
  must save whole-`Queue` outcomes together, not just individual pockets behind
  [`PocketRecords`](../../../crates/libpachinko/src/records.rs), to keep lease-end updates atomic
  ([decision 0020](../../../docs/decisions/0020-held-set-until-lease-ends.md)) and lease IDs
  strictly rising across restarts
  ([decision 0025](../../../docs/decisions/0025-caller-contract.md)).
- **Google Cloud's Regional Hyperdisk Balanced HA changes the cost picture.** Unlike AWS EBS,
  Google Cloud copies Hyperdisk Balanced HA data across two zones synchronously with `$0`
  cross-zone network fees. With GCS disaster-recovery backups, an LSM engine costs `$101/mo` at
  1,000 events/s and `$1,017/mo` at 100,000 events/s on GKE Standard. Pure GCS Standard primary
  (`100 ms` batching) costs `$201/mo` at 1,000 events/s and `$795/mo` at 100,000 events/s. SlateDB
  hybrid mode (100 GiB Hyperdisk Balanced HA WAL plus GCS Standard files) costs `$85/mo` at 1,000
  events/s and `$680/mo` at 100,000 events/s, provided you turn on
  `LocalFileSystem::with_fsync(true)`.
- **Avoid two costly Google Cloud bucket settings.** Do not use a Multi-Region (`US`) or
  Dual-Region GCS bucket for a high-throughput queue: inter-region replication costs `$0.02/GiB`
  written (`$5,013/mo` at 100,000 events/s). Do not turn on Hierarchical Namespace on a Standard
  bucket: it raises write and list operation fees by 30%, from `$0.005` to `$0.0065` per 1,000.

## Where to find what you need

| If you want to know... | Go to |
| --- | --- |
| What technical terms and acronyms mean | [Key terms](#key-terms) |
| What `pachinko`'s codebase requires from storage | [What pachinko requires from a storage engine](#what-pachinko-requires-from-a-storage-engine) |
| How RocksDB and the six alternatives compare | [How the storage options compare](#how-the-storage-options-compare) |
| Detailed pros and cons for `redb` and LMDB | [redb](#redb) and [LMDB (via heed)](#lmdb-via-heed) |
| Whether SlateDB can write to local disk | [Using SlateDB with local disk](#using-slatedb-with-local-disk) |
| Monthly Google Cloud costs at 1,000 and 100,000 events/s | [Monthly operating costs on Google Cloud](#monthly-operating-costs-on-google-cloud) |
| Which cloud settings cause surprise bills | [What drives the bill](#what-drives-the-bill) |
| What must change in `pachinko` for any database | [Changes pachinko needs regardless of engine](#changes-pachinko-needs-regardless-of-engine) |
| What was verified and what was estimated | [How this report was made and what to trust](#how-this-report-was-made-and-what-to-trust) |

## Key terms

- **Write-ahead log (WAL):** An append-only file that records each change before the server tells
  the caller the write succeeded. On restart, the server replays this log to recover state.
- **LSM-tree (log-structured merge-tree):** A storage layout used by RocksDB, Fjall, and SlateDB.
  It buffers writes in memory, writes them as sorted files (called **SSTs** or sorted string
  tables), and merges old files in the background (**compaction**).
- **Copy-on-write (CoW) B+tree:** A storage layout used by `redb` and LMDB. Instead of changing
  existing disk pages in place, every commit writes new copies of the modified leaf and parent
  pages, then flips a root pointer atomically. Reads are very fast, and crash recovery is simple,
  but frequent random updates rewrite more pages and grow the file until space is reclaimed.
- **`mmap` (memory-mapped I/O):** Mapping a database file directly into a process's virtual address
  space so reads can access OS page-cache bytes without copying them. In Rust, `mmap` APIs are
  marked `unsafe` because external changes to the file can cause Undefined Behavior.
- **`fsync` / `fdatasync`:** Operating-system calls that force buffered file data from memory onto
  durable storage. Without them, a power cut or VM crash can erase recent writes.
- **Recovery Point Objective (RPO):** The maximum amount of recent data you could lose after a
  crash or zone outage. An RPO of `0` means no acknowledged writes are lost.
- **IOPS:** Input/output operations per second that a disk can perform.
- **GiB, MiB, TiB, KiB:** Binary data units (`1 KiB = 1,024 bytes`, `1 MiB = 1,024 KiB`,
  `1 GiB = 1,024 MiB`, `1 TiB = 1,024 GiB`). Google Cloud bills disks, memory, and storage in GiB.
- **FFI (Foreign Function Interface):** Code that lets Rust call libraries written in C or C++.
- **DST (Deterministic Simulation Testing):** Running a storage engine inside a controlled,
  repeatable simulator that injects crashes, delays, and network errors to find bugs.
- **MC/DC (Modified Condition/Decision Coverage):** A strict software testing standard that proves
  every condition in every branch can independently affect the outcome.
- **CUD (Committed Use Discount):** A 1-year or 3-year Google Cloud spending commitment that lowers
  compute prices.

## What pachinko requires from a storage engine

Any storage layer must fit the rules and measurements already in `pachinko` at commit `355e0be`:

| Requirement | Where it is defined | Why it matters for storage |
| --- | --- | --- |
| Single Tokio owner task | [`crates/pachinko/src/actor.rs`](../../../crates/pachinko/src/actor.rs) (`own`, `COMMAND_CAPACITY = 1024`), [decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md) | One task applies commands one at a time. Syncing to disk or GCS after every single command would make throughput collapse. The owner must batch commits. |
| Whole-queue state | [`crates/libpachinko/src/queue.rs`](../../../crates/libpachinko/src/queue.rs), [`crates/libpachinko/src/records.rs`](../../../crates/libpachinko/src/records.rs) | `PocketRecords` holds only one pocket's records. `Queue` also holds `active_by_consumer`, `pockets`, `leases`, `shed`, `next_position`, `latest`, and `last_lease_id`. |
| Atomic lease-end updates | [decision 0020](../../../docs/decisions/0020-held-set-until-lease-ends.md), [decision 0025](../../../docs/decisions/0025-caller-contract.md) | Ending a lease must reconcile all held records in one atomic step. Lease IDs (`last_lease_id`) must also never repeat or move backward after a restart. |
| Unbounded queue and large payloads | [`docs/specs/pachinko.allium`](../../../docs/specs/pachinko.allium), [decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md) | `NeverRefusedForCapacity` forbids rejecting writes when full. Payloads reach 1 MiB (16 MiB body, 1,000 rows per batch). Superseded and dead-letter items stay for 12 hours by default. In-memory `MemoryRecords` grew to 4,510 MiB RAM in 10 seconds of MVP batch load (8,191 MiB in PR 38). |
| High throughput baseline | [decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md) | Measured on loopback in the MVP: 60,439 single publishes/s (64 clients) and 904,824 batch rows/s (8 clients, 256 rows/batch). |
| Fast, small container build | [`Dockerfile`](../../../Dockerfile), [`Cargo.toml`](../../../Cargo.toml), [decision 0015](../../../docs/decisions/0015-container-image.md) | Builds on `rust:1.99.1-slim-bookworm` and ships in `gcr.io/distroless/cc-debian12:nonroot` (`linux/amd64`). Release build with fat LTO took 6.24 s uncached and produced a 9.4 MB image. |
| No `unsafe` in workspace crates | [`Cargo.toml`](../../../Cargo.toml) (`[workspace.lints.rust]`, `unsafe_code = "forbid"`), `AGENTS.md` Invariant 4 | Crates that require callers to write `unsafe` (such as `heed::EnvOpenOptions::open` for LMDB `mmap`) cannot be called from `crates/pachinko/` without relaxing Invariant 4. |
| Strict dependency policy | [`deny.toml`](../../../deny.toml), [decision 0007](../../../docs/decisions/0007-dependency-policy.md) | Only listed permissive licenses (`Apache-2.0`, `MIT`, `BSD-*`, `ISC`, `Zlib`, `0BSD`, `Unicode-3.0`, `Unlicense`, `CC0-1.0`) are allowed. `OLDAP-2.8` (LMDB) is not listed, and `openssl-sys` is banned. Checks cover Linux, macOS, and Windows. `libpachinko` must stay free of I/O effects (`just effects`). |

## How the storage options compare

The two tables below compare RocksDB against six alternatives. Monthly cost estimates come from the
Google Cloud `us-central1` model in
[Monthly operating costs on Google Cloud](#monthly-operating-costs-on-google-cloud). They assume
GKE Standard (`n4-standard-2` at 1,000 events/s and `n4-standard-16` at 100,000 events/s), 1 KiB
per serialized event, and a 730-hour month, excluding the `$73/mo` GKE cluster fee.

### Technical fit and monthly Google Cloud cost

| Option | Tokio async fit | GCS backup story | Write latency and speed | Spills beyond RAM | Monthly cost at 1,000 events/s | Monthly cost at 100,000 events/s |
| --- | --- | --- | --- | --- | --- | --- |
| [SlateDB](https://slatedb.io/) (`0.18.1`, Apache-2.0) | Native async Tokio | Built in (writes straight to GCS; optional local WAL) | High batched throughput; ~120–180 ms on GCS (`100 ms` flush) or ~5–15 ms with local WAL | Yes (LSM on GCS + local cache) | **GCS (`100 ms`):** ~$201<br>**Hybrid WAL:** ~$85 | **GCS (`100 ms`):** ~$795<br>**Hybrid WAL:** ~$680 |
| [Fjall](https://fjall-rs.github.io/) (`3.1.13`, `MIT OR Apache-2.0`) | Sync (needs 1 writer thread) | Build your own (upload snapshots via `object_store`) | Very high local speed; < 1–2 ms local `fdatasync` | Yes (LSM + optional blob storage) | **Zonal disk:** ~$85<br>**HA disk:** ~$101 | **Zonal disk:** ~$804<br>**HA disk:** ~$1,017 |
| Custom command WAL + GCS snapshots | Native (I/O task + group commit) | Simple (upload closed WAL files and snapshots) | Highest possible (in-memory reads, sequential writes; < 1–2 ms) | No (active queue stays in RAM) | **Zonal disk:** ~$85<br>**HA disk:** ~$101 | **Zonal disk:** ~$632<br>**HA disk:** ~$673 *(if queue fits in 64 GiB RAM)* |
| [`redb`](https://github.com/cberner/redb) (`5.0.1`, `MIT OR Apache-2.0`) | Sync (needs 1 writer thread) | Build your own (single-file full copy; no incremental WAL) | Fast sorted appends and pops; slower on mixed-churn batches; < 1–2 ms local `fsync` | Yes (single-file CoW B+tree) | **Zonal (400 GiB + hourly GCS):** ~$108<br>**HA:** ~$140 | *Not recommended* (CoW write/space bloat, blocking `compact()`, multi-TiB backup limits) |
| [LMDB](https://www.openldap.org/doc/admin27/guide.html) via [`heed`](https://github.com/meilisearch/heed) (`0.23.1`, `MIT` + `OLDAP-2.8`) | Sync C FFI (`read_txn_without_tls` for `Send` reads; 1 writer thread) | Built-in live copy (`copy_to_file` / `mdb_copy -c`), but full file only (no incremental WAL) | Fastest zero-copy reads and pops; slower on mixed-churn batches; < 1–2 ms local `fsync` | Yes (up to fixed `map_size`) | **Zonal (400 GiB + hourly GCS):** ~$108<br>**HA:** ~$140 | *Not recommended* (CoW write/space bloat, fixed `map_size`, `mdb_copy` read-txn freelist growth) |
| [SQLite](https://www.sqlite.org/) (WAL) + [Litestream](https://litestream.io/) (`v0.5.16`+, Apache-2.0) | Sync (1 writer thread; `rusqlite` `0.35+`, MIT) | Turnkey (Litestream streams 4 KiB pages to GCS) | Good at 1,000/s; slows down under heavy queue churn | Yes | **Zonal disk:** ~$99<br>**HA disk:** ~$115 | *Not suitable* (hits single-writer B-tree and 4 KiB page-shipping limits) |
| [RocksDB](https://rocksdb.org/) (`rocksdb` `0.25.0` or `rust-rocksdb` `0.55.0`) | Sync C++ FFI (needs 1 writer thread) | Build your own (`BackupEngine` targets local filesystems) | Very high local speed; < 1–2 ms local `fdatasync` | Yes (LSM + BlobDB) | **Zonal disk:** ~$85<br>**HA disk:** ~$101 | **Zonal disk:** ~$804<br>**HA disk:** ~$1,017 |

### Setup effort, maturity, and testing

| Option | Setup and build effort | Maturity and support | How it is tested |
| --- | --- | --- | --- |
| [SlateDB](https://slatedb.io/) (`0.18.1`) | Low for GCS; pure Rust (`object_store` `gcp` uses `rustls`, no `openssl-sys`). | Young (started 2024, pre-1.0, releases every 2 months with backward-compatible upgrades). Backed by multiple organizations under the [Commonhaus Foundation](https://www.commonhaus.org/activity/220.html). | Built-in deterministic simulation testing (DST) and fault injection. Delegates raw byte durability to GCS. |
| [Fjall](https://fjall-rs.github.io/) (`3.1.13`) | Low build effort (100% safe Rust); medium work to build GCS backups. | Growing (started 2023; v3 shipped in 2026; `lsm-tree` v4 RC underway). **High bus-factor risk:** mainly one maintainer. | Model tests, targeted fuzzing, file checksums, and safe Rust. Still fixing edge cases (such as MVCC GC and flush-sync stalls). No DST or Jepsen tests. |
| Custom command WAL + GCS snapshots | Medium: you write framing, checksums, and recovery, but skip mapping `Queue` into KV bytes. | 100% owned by `pachinko`. No upstream bus factor, but maintainers own all upkeep. | Small code surface. `pachinko`'s Allium spec, Quint model, and proptest suite ([`tests/queue/invariants.rs`](../../../crates/libpachinko/tests/queue/invariants.rs)) can test crash replay directly. |
| [`redb`](https://github.com/cberner/redb) (`5.0.1`) | Very low build effort: pure Rust, 100% safe caller API, fits `deny.toml` and `Dockerfile`. Medium-high work to build GCS backups and compaction scheduling. | Mature for Rust (started 2021, v5.0.1, 5.1k stars, 20M+ downloads, used by Iroh and Bitcoin Ordinals). **High bus-factor risk:** primarily one maintainer (`cberner`). | `cargo-fuzz` targets, integration tests, page checksums, and `check_integrity()`. Recent releases still fixed rare savepoint, I/O-error, and repair bugs. No DST or Jepsen tests. |
| [LMDB](https://www.openldap.org/doc/admin27/guide.html) via [`heed`](https://github.com/meilisearch/heed) (`0.23.1`) | **Blocked by two repo rules:** `heed`'s `unsafe fn open` conflicts with `unsafe_code = "forbid"`, and LMDB's `OLDAP-2.8` license is not in `deny.toml`. Plain C build is lighter than RocksDB's C++17/`libclang`. | **Battle-tested C core** (15+ years, Symas/OpenLDAP, optional paid support, used by Postfix, PowerDNS, Monero, Meilisearch). `heed` is actively maintained by Meilisearch (36 contributors). | 15+ years of production hardening across mission-critical systems. **Caveat:** stable `mdb.master` has no page checksums (`mdb.master3` / `heed3` adds them but is not yet stable). |
| [SQLite](https://www.sqlite.org/) + [Litestream](https://litestream.io/) | Low app code, but bundles C SQLite and adds a Go sidecar process, complicating [decision 0015](../../../docs/decisions/0015-container-image.md). | **Split:** SQLite has 25+ years of consortium-funded support. Litestream (`0.5.x`, pre-1.0) is backed by Fly.io with a smaller team. | SQLite is the industry gold standard (100% MC/DC via TH3, power-loss and OOM fault injection). Litestream is widely used but less exhaustively tested than SQLite. |
| [RocksDB](https://rocksdb.org/) (baseline) | High: C++17, `libclang`/`bindgen` in [`Dockerfile`](../../../Dockerfile), long builds, complex tuning, and custom GCS backups. | Battle-tested (14+ years, Meta-backed, wide corporate use). Licenses: Apache-2.0 crates wrapping dual `Apache-2.0 OR GPL-2.0` C++. Caveat: Rust bindings are community wrappers, not Meta-official. | Gold-standard LSM crash testing (`db_stress` and `db_crashtest.py`), including simulations of lost OS write buffers. |

## Closer look at each option

### SlateDB

SlateDB (`0.18.1`, about 127,000 lines of code, Apache-2.0) is an async Rust LSM-tree built on
Tokio and Apache Arrow's `object_store` crate (`^0.14.0`).

What works well for `pachinko`:

- **No separate backup pipeline:** When GCS is the primary store, SlateDB writes WAL files,
  compacted SSTs, and manifests directly to GCS. Conditional writes (`If-None-Match` and
  `If-Match`) prevent two nodes from writing at once. Checkpoints and clones are built in.
- **Bounded memory:** Cold records spill to GCS. Hot reads stay fast using in-memory block caches,
  `FoyerHybridCache`, or `ObjectStoreMirror` (RFC 0034, which replaces the deprecated
  `CachedObjectStore` in `0.18`).
- **Atomic lease-end updates:** SlateDB supports atomic write batches and serializable
  transactions, meeting [decision 0020](../../../docs/decisions/0020-held-set-until-lease-ends.md).
- **Clean fit with `deny.toml`:** Enabling `object_store`'s `gcp` feature pulls in
  `gcp-base + reqwest (rustls) + aws-lc-rs`, so `openssl-sys` stays out of
  [`deny.toml`](../../../deny.toml). *(Build note: `aws-lc-rs` compiles C code with CMake. If you
  want to avoid CMake in [`Dockerfile`](../../../Dockerfile), `object_store` also supports
  `gcp-base + ring` with `reqwest/rustls`.)*
- **Strong governance and testing for a young project:** SlateDB is part of the
  [Commonhaus Foundation](https://www.commonhaus.org/activity/220.html) and runs a deterministic
  simulation testing (DST) harness.

Trade-offs to weigh:

- **Shorter track record:** At `0.18.1`, SlateDB has far fewer production years than RocksDB, LMDB,
  or SQLite, though its bi-monthly releases keep storage upgrades backward-compatible.
- **Higher write latency on GCS alone:** Waiting for GCS durability (`DurabilityLevel::Remote`)
  means each write waits for `flush_interval` plus one GCS network round trip (~120–180 ms at a
  `100 ms` flush window).
- **Related Rust prior art:** [Taquba](https://lib.rs/crates/taquba) is a single-process durable
  Rust task queue built on SlateDB. Its documentation notes the same latency trade-off and
  recommends `wal_object_store` when lower write latency is needed.

#### Using SlateDB with local disk

Because SlateDB uses the `object_store::ObjectStore` trait for all I/O, it can write to local disk
in two ways:

1. **Full local disk (`LocalFileSystem`):** Pass `object_store::local::LocalFileSystem` to
   `Db::open`. Every WAL file, SST, and manifest stays on a local volume. This is convenient for
   local development and lets you move to GCS later by changing configuration alone.
2. **Hybrid mode (`with_wal_object_store`):** Keep the WAL on a local Hyperdisk volume while
   storing L0 SSTs, compacted SSTs, and manifests in GCS Standard. On GKE, a 100 GiB **Regional
   Hyperdisk Balanced HA** volume (`$16/mo`) removes GCS WAL write fees (`$131–$1,314/mo` down to
   `$0`), cuts durable write latency to ~5–15 ms, keeps 2-zone WAL survival on zone failure, and
   still compacts all data straight into GCS.

Watch out for two issues when using `LocalFileSystem`:

- **Turn on `with_fsync(true)` for real durability.** By default, `LocalFileSystem::new` writes a
  temporary file and renames it into place without calling `fsync` on the file or parent directory.
  A process crash survives via the OS page cache, but a power cut or VM crash can leave 0-byte
  files or silently drop committed data (see
  [`delta-rs#4934`](https://github.com/delta-io/delta-rs/issues/4934)). `object_store` `0.14.0`
  (which `slatedb` already uses) added `LocalFileSystem::with_fsync(true)`, which syncs both file
  data and the parent directory on Unix. Always enable it for durable local-disk runs and test
  crash recovery.
- **One new file per WAL flush.** Unlike RocksDB or Fjall, SlateDB does not append to one open WAL
  file. It creates a new immutable file on every flush. At `10–50 ms` batching (20–100 files/s),
  Linux `ext4` or `xfs` on Hyperdisk handles this well. Flushing every sub-millisecond would create
  heavy filesystem metadata and directory-fsync overhead.

### Fjall v3

Fjall (`3.1.13`, `MIT OR Apache-2.0`) is a RocksDB-style LSM-tree written in 100% safe Rust
(`lsm-tree` `3.1.10`, with v4 release candidates in late 2026).

- **Strengths:** No C++ toolchain, fast Docker builds, multiple keyspaces with atomic cross-keyspace
  write batches, MVCC snapshots, and optional key-value separation (storing large values in a value
  log so compaction does not keep rewriting 1 MiB `pachinko` payloads).
- **Trade-offs:** Its API is synchronous, so you must run it on a dedicated writer thread behind a
  Tokio channel. You must build and maintain your own GCS backup uploader. Most importantly, one
  maintainer drives the project, and serious LSM edge cases are still being fixed—for example,
  flush and compaction sync stalls across keyspaces in
  [`fjall-rs/lsm-tree#351`](https://github.com/fjall-rs/lsm-tree/issues/351) and MVCC
  garbage-collection bugs.

### Custom command WAL with GCS snapshots

This approach follows the design studied in
[`.scratch/research/apache-iggy/durability-and-recovery.md`](../apache-iggy/durability-and-recovery.md)
and the earlier `LogRecords` prototype noted in
[decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md).

- **Strengths:** `libpachinko`'s `Queue` is already a deterministic state machine with injected
  `Clock` and `LeaseIds` traits. To make it durable, you only need to append compact, checksummed
  command records (carrying the stamped time `at` and any granted `LeaseId`) before replying. Reads
  stay in RAM at full speed. Sequential WAL writes avoid LSM compaction overhead. Closed WAL
  segments and periodic snapshots upload straight to GCS via `object_store`. You can also use
  `pachinko`'s existing proptest walk
  ([`crates/libpachinko/tests/queue/invariants.rs`](../../../crates/libpachinko/tests/queue/invariants.rs))
  to test torn-tail truncation and crash replay directly.
- **Trade-offs:** Memory stays unbounded. If unconsumed backlogs grow larger than a node's RAM,
  you still need disk spill or a key-value store. Maintainers also own WAL framing, checksums,
  segment rotation, crash recovery, and format upgrades.

### redb

[`redb`](https://github.com/cberner/redb) (`5.0.1`, published 2026-12-02, ~35,000 lines of code,
MSRV 1.90, `MIT OR Apache-2.0`) is a pure-Rust embedded key-value store loosely inspired by LMDB.
It stores typed tables in a single file using copy-on-write (CoW) B+trees over explicit file I/O
(`FileBackend` with an in-memory page cache, avoiding `mmap` safety hazards).

What works well for `pachinko`:

- **Zero build or policy friction:** Pure Rust with no C/C++ compiler, no `libclang`, and no
  `openssl-sys`. Its public API (`Database::create`, `begin_write`, `begin_read`) is 100% safe
  Rust, so it complies with `unsafe_code = "forbid"` in [`Cargo.toml`](../../../Cargo.toml) and
  [`deny.toml`](../../../deny.toml) out of the box.
- **Atomic multi-table transactions and strong defaults:** One `WriteTransaction` can update
  pockets, leases, and `last_lease_id` atomically
  ([decision 0020](../../../docs/decisions/0020-held-set-until-lease-ends.md),
  [decision 0025](../../../docs/decisions/0025-caller-contract.md)). Page checksums are stored in
  parent pointers and headers, crash recovery runs automatically on open, and `Durability::Immediate`
  is the default.
- **Fast sorted appends, pops, and `len()`:** In `redb`'s own benchmark (Ryzen 9950X3D, Samsung
  9100 PRO NVMe), `redb` reached `4.38M` sorted inserts/s, `1.73M` pops/s, and `0 ms` `len()`,
  compared with `1.94K` pops/s for RocksDB and `2.63K` for Fjall (where LSM engines hit
  front-of-queue tombstones).

Trade-offs to weigh:

- **High write and space amplification under mixed queue churn:** Every batched commit copies the
  modified 4 KiB leaf pages and every parent branch page up to the root. In `redb`'s own benchmark,
  small-batch mixed writes reached `79.2K keys/s` versus `205K` for RocksDB and `254K` for Fjall,
  and the uncompacted file grew to **`4.00 GiB` versus `650.89 MiB` compacted (~6.3x bloat)**.
  In SurrealDB's October 2026 `crud-bench` suite (500K keys, synchronous durability), `redb` was
  omitted from the synchronous table because its run was too slow to finish at that dataset size.
- **Blocking manual compaction:** `Database::compact(&mut self, CompactionMode)` shrinks the file,
  but requires `&mut self` (exclusive access, pausing writes). There is no background compaction.
- **No incremental GCS backup:** `redb` has no WAL or immutable SST files to stream to GCS. Its
  `StorageBackend` trait expects synchronous random-access byte offsets (`read`, `write`, `set_len`,
  `sync_data`), which does not map onto immutable GCS objects. Backing up to GCS means copying the
  entire single database file (giving hourly/daily RPO rather than sub-minute RPO) or writing a
  separate logical change log.
- **Strict durability choices:** `redb` offers `Durability::Immediate` (`fsync` per commit) or
  `Durability::None` (in-memory only). The maintainer deliberately declines an intermediate
  "OS page cache without `fsync`" mode to prevent silent corruption on power loss
  ([`cberner/redb#751`](https://github.com/cberner/redb/issues/751)), so `pachinko` must batch
  writes aggressively inside each `WriteTransaction`.
- **Single-maintainer risk:** Although `redb` is widely adopted (5.1k stars, 20M+ downloads, used
  by Iroh and Bitcoin Ordinals) and uses `cargo-fuzz`, development rests mainly on one author
  (`cberner`), and recent releases still patched rare corruption and space-leak bugs during
  savepoint restore, transient I/O errors, and repair fallback.

### LMDB (via heed)

**LMDB** (Lightning Memory-Mapped Database) was created in 2011 by Howard Chu at Symas Corporation
for OpenLDAP. It is a tiny, battle-tested C library (`mdb.c` and `midl.c`) that maps a single
copy-on-write B+tree file (`data.mdb`) directly into virtual memory via `mmap`. In Rust, the
leading wrapper is Meilisearch's [`heed`](https://github.com/meilisearch/heed) (`0.23.1`, published
2026-10-26, `MIT`, 928 stars, 36 contributors, wrapping `lmdb-master-sys`).

What works well for `pachinko`:

- **Proven stability and tiny C build:** Over 15 years of production use in OpenLDAP, Postfix,
  PowerDNS, Monero, and Meilisearch, with optional Symas commercial support. Compiling a few C files
  is far faster and simpler than compiling C++17 RocksDB with `libclang`.
- **Extreme read and pop speed, zero compaction pauses:** Readers dereference memory-mapped pages
  directly from the OS page cache with zero copies. In `redb`'s benchmark, LMDB led at `7.74M`
  sorted inserts/s, `6.36M` pops/s, and up to `33.6M` multi-threaded reads/s, with ACID
  multi-database transactions and zero background compaction stalls.
- **Built-in live snapshot copy:** `Env::copy_to_file` / `Env::copy_to_path` with
  `CompactionOption::Enabled` (`mdb_copy -c`) writes a consistent, compacted copy of the live
  database without blocking writers.

Why LMDB creates major friction in `pachinko`:

- **Conflicts with Invariant 4 (`unsafe_code = "forbid"`):** Because LMDB relies on `mmap`,
  `heed` marks `EnvOpenOptions::open`, `Env::resize`, and `Env::set_flags` as `unsafe fn`
  ([`EnvOpenOptions` docs](https://docs.rs/heed/latest/heed/struct.EnvOpenOptions.html)). Any
  external write to `data.mdb`, broken lock file, or resize while a transaction is open causes
  Undefined Behavior. Calling `heed` from `crates/pachinko/` violates
  [`Cargo.toml`](../../../Cargo.toml)'s `unsafe_code = "forbid"` rule unless that invariant is
  relaxed.
- **License not allowed in `deny.toml`:** `heed` is `MIT`, but statically links LMDB under the
  **OpenLDAP Public License (`OLDAP-2.8`)**, which is not in [`deny.toml`](../../../deny.toml)'s
  allowlist. Adopting LMDB requires amending [`deny.toml`](../../../deny.toml) under decision 0007
  — or switching to **`libmdbx`**, an Apache-2.0-licensed fork of LMDB (used by Reth via
  `reth-libmdbx` / `signet-libmdbx`, which also adds dynamic geometry and automatic shrinking,
  though it still relies on C FFI, `mmap`, and `unsafe` open, and aborts the process on certain C
  constraint errors).
- **Fixed `map_size` clashes with `NeverRefusedForCapacity`:** LMDB requires declaring a maximum
  file size (`map_size`) up front. Exceeding it returns `MDB_MAP_FULL`. Growing `map_size` at
  runtime requires stopping *all* active read and write transactions and calling
  `unsafe { env.resize(...) }`, which LMDB does not guard against concurrent use.
- **No auto-shrinking and freelist bloat during backups:** Deleted queue pages go to an internal
  freelist (`data.mdb` never shrinks on disk — `3.35 GiB` uncompacted versus `741.61 MiB` compacted
  in `redb`'s benchmark). Worse, any long-lived read transaction — including a slow `mdb_copy`
  backup of a large database while `98 MiB/s` of queue writes keep arriving — prevents page reuse
  and causes rapid disk growth.
- **No page checksums on stable `mdb.master`:** Standard LMDB (`heed`) does not checksum pages;
  checksums and encryption-at-rest live on the unreleased `mdb.master3` branch (`heed3`).
- **No incremental GCS backup and Tokio caveats:** Like `redb`, LMDB has no WAL or SSTs to stream
  incrementally to GCS; `copy_to_file` copies the entire database every time. For Tokio, writes
  need a dedicated blocking thread, reads must open with `read_txn_without_tls()` (`MDB_NOTLS`) to
  be `Send`, and crashed processes require calling `env.clear_stale_readers()`.

### SQLite with Litestream

- **Strengths:** SQLite's crash-recovery testing (100% MC/DC via TH3 and 25+ years of power-loss
  hardening) is unmatched. Atomic lease-end reconciliation is one SQL transaction. Litestream
  (`v0.5.16`+, Fly.io-backed) streams SQLite WAL changes to GCS continuously in LTX format with
  almost no custom backup code.
- **Trade-offs:** Under heavy queue churn (rapid inserts, supersedes, deletes, and TTL decays),
  SQLite's single-writer B-tree generates heavy page churn and checkpoint stalls. Litestream ships
  whole modified 4 KiB pages rather than compact logical updates, which inflates GCS upload size
  and Class A request counts. Running Litestream also adds a Go sidecar process (complicating
  [decision 0015](../../../docs/decisions/0015-container-image.md)'s single distroless binary), and
  `rusqlite` bundles C SQLite. *(Pure-Rust LTX libraries such as `cellar-ltx` and `walrust` exist
  but are young and pre-1.0.)*

### RocksDB

- **Strengths:** Over 14 years of Meta-backed production use and gold-standard LSM crash testing
  (`db_stress`, `db_crashtest.py`, and lost-buffered-write simulations).
- **Trade-offs:** Highest friction in this repo. It requires C++17 and `libclang`/`bindgen` inside
  [`Dockerfile`](../../../Dockerfile), stretches release LTO builds from seconds to minutes, adds
  cross-platform build risk across [`deny.toml`](../../../deny.toml)'s three targets, relies on
  community FFI bindings (`rocksdb` `0.25.0` or fork `rust-rocksdb` `0.55.0`), blocks Tokio unless
  wrapped in a writer thread, exposes hundreds of tuning flags, and still needs a custom GCS backup
  service.

## Monthly operating costs on Google Cloud

### Assumptions and verified Google Cloud rates

Every cost figure below uses Google Cloud's standard **730-hour billing month (`2,628,000`
seconds)** and **binary GiB (`1 GiB = 2^30 bytes`)** in **`us-central1` (Iowa)**.

Workload assumptions (1 KiB average serialized event, including payload, keys, and framing):

- **Low end (1,000 events/s):** `0.98 MiB/s` written, or **`2,506.3 GiB/mo` (`2.45 TiB/mo`)**.
  Assumed steady-state size: `100 GiB` in GCS (active queue, 12-hour superseded/dead-letter
  retention, and backups) and `200 GiB` on Hyperdisk for LSM engines or a custom WAL. For CoW
  B+trees (`redb` and LMDB), `400 GiB` Hyperdisk is budgeted to absorb uncompacted file bloat and
  `map_size` headroom, plus hourly `100 GiB` compacted full snapshots to GCS (`200 GiB` kept for
  the latest two snapshots).
- **High end (100,000 events/s):** `97.66 MiB/s` written, or **`250,625.6 GiB/mo`**
  (**`244.75 TiB/mo`**). Assumed steady-state size: `2,048 GiB` (`2 TiB`) in GCS and `2,048 GiB` on
  Hyperdisk (`10,000` IOPS and `500 MiB/s` to cover LSM compaction). For a custom sequential WAL
  with no LSM compaction, `512 GiB` at baseline `3,000` IOPS and `140 MiB/s` is enough.

| Google Cloud resource (`us-central1`, Dec 2026) | Verified list price | Key details |
| --- | --- | --- |
| GCS Standard (Regional, flat namespace) | `$0.000027397`/GiB-hr (`$0.0200`/GiB-mo)<br>Class A: `$0.005`/1,000 \| Class B: `$0.0004`/1,000 | Replicated across zones in `us-central1`. `$0` retrieval and `$0` transfer to/from GKE in the same region. Turning on Hierarchical Namespace raises Class A to `$0.0065`/1,000 (+30%). |
| GCS Rapid Storage (Zonal bucket) | `$0.000150685`/GiB-hr (`$0.1100`/GiB-mo)<br>Class A: `$0.00113`/1,000 \| Class B: `$0.0002`/1,000<br>Class C: `$0.000625`/1,000 \| Class D: `$0.00002`/1,000 | Single zone; `$0` retrieval. Class C/D apply to gRPC `BidiWriteObject` appendable objects. JSON API writes are not supported (XML single-shot PUT or gRPC only). |
| GCS Dual-Region or Multi-Region (`US`) | `$0.02`/GiB inter-region replication | Charged on all bytes written (`$5,013/mo` at 100,000 events/s). Do not use for high-throughput queues. |
| Hyperdisk Balanced (Zonal) | `$0.08`/GiB-mo (`$0.000109589`/GiB-hr)<br>Extra: `$0.005`/IOPS-mo, `$0.04`/MiB/s-mo | First `3,000` IOPS and `140 MiB/s` are free. Required on `n4`, `c4`, and `c4a` GKE nodes (`pd-ssd` cannot attach and costs `$0.17`/GiB-mo). |
| Hyperdisk Balanced HA (Regional, 2-zone sync) | `$0.16`/GiB-mo (`$0.000219178`/GiB-hr)<br>Extra: `$0.010`/IOPS-mo, `$0.08`/MiB/s-mo | Same free baseline (`3,000` IOPS and `140 MiB/s`). **`$0` cross-zone transfer fee** between disk replicas. |
| GKE Standard (`n4-standard`, `x86_64`) | `n4-standard-2` (2 vCPU, 8 GiB): `$0.0907`/hr (`$66.21`/mo)<br>`n4-standard-16` (16 vCPU, 64 GiB): `$0.7256`/hr (`$529.69`/mo) | Matches [`Dockerfile`](../../../Dockerfile) (`linux/amd64`) and supports Hyperdisk. (`c4a-standard-2` ARM Axion is `$0.0898`/hr.) |
| GKE Autopilot (General Purpose Pod) | `$0.0445`/vCPU-hr + `$0.0049225`/GiB-hr | 2 vCPU / 8 GiB = `$93.72`/mo; 16 vCPU / 64 GiB = `$749.74`/mo. Spot Pods cut cost ~70%; 1-year and 3-year CUDs cut cost ~20–45%. |
| GKE cluster management fee | `$0.10`/hr (`$73.00`/mo per cluster) | Google gives a `$74.40`/mo credit covering one Autopilot or Zonal Standard cluster per billing account. Regional Standard clusters always pay `$73`/mo. Not included in per-workload totals below. |
| Cross-zone VPC egress (within `us-central1`) | `$0.01`/GiB | Billed once on egress (half of AWS's `$0.02`/GB billed on both sides). |

### Cost comparison by setup

All totals are rounded to the nearest dollar from the 730-hour Python model. Each cell shows
**Storage + Network | Total with GKE Standard | Total with GKE Autopilot**.

| Setup | Data safety and RPO | Write ack latency | 1,000 events/s *(Storage+Net \| +Std \| +Autopilot)* | 100,000 events/s *(Storage+Net \| +Std \| +Autopilot)* |
| --- | --- | --- | --- | --- |
| **1. Zonal Hyperdisk Balanced + GCS DR** *(1 Pod, RocksDB or Fjall)* | 1 zone; RPO = 30–60 s backup lag | < 1 ms | **$19** \| **$85** \| **$113** | **$274** \| **$804** \| **$1,024** |
| **2. Regional Hyperdisk Balanced HA + GCS DR** *(1 active Pod, LSM)* | 2-zone sync; RPO = 0 *(auto-reattaches on zone outage)* | ~1–2 ms | **$35** \| **$101** \| **$129** | **$487** \| **$1,017** \| **$1,237** |
| **3. Zonal or HA Hyperdisk + GCS DR** *(1 Pod, Custom RAM WAL)* | 1 zone (Zonal) or 2-zone sync (HA) | < 1–2 ms | **Zonal:** $19 \| $85 \| $113<br>**HA:** $35 \| $101 \| $129 | **Zonal:** $102 \| $632 \| $852<br>**HA:** $143 \| $673 \| $893 |
| **4. Zonal or HA Hyperdisk + hourly GCS DR** *(1 Pod, `redb` or LMDB, 400 GiB disk)* | Zonal: 1-hr GCS RPO; HA: RPO = 0 on zone outage, 1-hr off-disk DR | < 1–2 ms | **Zonal:** $42 \| $108 \| $136<br>**HA:** $74 \| $140 \| $168 | *Not recommended* *(CoW bloat + multi-TiB compaction/copy limits)* |
| **5. 3-Pod Multi-Zone Replication (Raft/VSR) + GCS DR** | 3-zone sync; RPO = 0 *(hot failover)* | ~2–5 ms | **$76–$101** \| **$275–$300** \| **$357–$382** | **$3,207–$5,713** \| **$4,796–$7,302** \| **$5,456–$7,962** |
| **6. GCS Standard Primary (Regional)** *(SlateDB, `100 ms` flush)* | Multi-zone; RPO = 0 | ~120–180 ms | **$134** \| **$201** \| **$228** | **$265** \| **$795** \| **$1,015** |
| **7. GCS Standard Primary (Regional)** *(SlateDB, `10 ms` flush)* | Multi-zone; RPO = 0 | ~30–60 ms | **$1,317** \| **$1,383** \| **$1,411** | **$1,448** \| **$1,978** \| **$2,198** |
| **8. GCS Rapid Zonal WAL (`10 ms`) + GCS Standard SSTs**\* | 1-zone WAL, then multi-zone in seconds | ~10–25 ms | **$300** \| **$366** \| **$394** | **$436** \| **$966** \| **$1,186** |
| **9. SlateDB Hybrid: Hyperdisk HA WAL (100 GiB) + GCS Standard SSTs** | 2-zone sync WAL + multi-zone SSTs; RPO = 0 on zone outage | ~5–15 ms | **$19** \| **$85** \| **$113** | **$150** \| **$680** \| **$900** |

*\*Notes on rows 8 and 9: Row 8 requires verifying `object_store` XML or gRPC support because GCS
Rapid buckets reject JSON API writes. Row 9 assumes the 100 GiB Hyperdisk Balanced HA WAL stays
within its free `3,000` IOPS / `140 MiB/s` baseline (`97.7 MiB/s` raw WAL writes at 100,000
events/s) and enables `LocalFileSystem::with_fsync(true)`. Adding an optional 512 GiB Zonal
Hyperdisk Balanced local read mirror (`ObjectStoreMirror`) at 100,000 events/s adds `$41/mo`.*

### Line-by-line cost breakdown

- **1. Zonal Hyperdisk Balanced + GCS DR (LSM):**
  - *1,000 events/s:* `200 GiB` Hyperdisk (`$16.00`) plus GCS DR (`160,400` 16 MiB PUTs = `$0.80`
    and `100 GiB` stored = `$2.00`) = **`$18.80/mo`**.
  - *100,000 events/s:* `2,048 GiB` Hyperdisk (`$163.84`), `7,000` extra IOPS (`$35.00`), and `360`
    extra MiB/s (`$14.40`) = `$213.24`. Add GCS DR (`4.01M` 64 MiB PUTs = `$20.05` and `2,048 GiB`
    stored = `$40.96`) = **`$274.25/mo`**.
- **2. Regional Hyperdisk Balanced HA + GCS DR (LSM):**
  - *1,000 events/s:* `200 GiB` Hyperdisk HA (`$32.00`) plus GCS DR (`$2.80`) = **`$34.80/mo`**.
  - *100,000 events/s:* `2,048 GiB` Hyperdisk HA (`$327.68`), `7,000` extra IOPS (`$70.00`), and
    `360` extra MiB/s (`$28.80`) = `$426.48`. Add GCS DR (`$61.01`) = **`$487.49/mo`**.
- **3. Zonal or HA Hyperdisk + GCS DR (Custom RAM WAL):**
  - *1,000 events/s:* Same as rows 1 and 2 (`$18.80/mo` Zonal, `$34.80/mo` HA).
  - *100,000 events/s:* `512 GiB` Hyperdisk at baseline `3,000` IOPS / `140 MiB/s` (`$40.96` Zonal
    or `$81.92` HA) plus GCS DR (`$61.01`) = **`$101.97/mo`** Zonal or **`$142.93/mo`** HA.
- **4. Zonal or HA Hyperdisk + hourly GCS DR (`redb` or LMDB):**
  - *1,000 events/s:* `400 GiB` Hyperdisk at free baseline (`$32.00` Zonal or `$64.00` HA) plus
    hourly `100 GiB` compacted full snapshots uploaded in 64 MiB chunks (`1,168,000` Class A PUTs =
    `$5.84`, `$0` same-region transfer) and `200 GiB` GCS storage (`$4.00`) = **`$41.84/mo`** Zonal
    or **`$73.84/mo`** HA. Sub-minute GCS RPO is impractical because copying a full 100 GiB file
    every minute would exceed disk read bandwidth.
  - *100,000 events/s:* Not modeled because sustained mixed queue churn triggers heavy CoW page
    rewrites, multi-TiB file bloat, and blocking compaction or long-lived backup-copy freelist
    growth.
- **5. 3-Pod Multi-Zone Replication (Raft/VSR) + GCS DR:**
  - *1,000 events/s:* `3 x $16.00` Hyperdisk (`$48.00`), GCS DR (`$2.80`), and cross-zone egress to
    2 followers (`2,506 GiB x 2 x $0.01` = `$50.13` uncompressed, or `$25.06` with 2:1 wire
    compression) = **`$75.86–$100.93/mo`** plus `3x` compute.
  - *100,000 events/s:* `3 x $213.24` Hyperdisk (`$639.72`), GCS DR (`$61.01`), and cross-zone
    egress to 2 followers (`250,626 GiB x 2 x $0.01` = **`$5,012.51` uncompressed**, or
    **`$2,506.26`** with 2:1 compression) = **`$3,206.99–$5,713.24/mo`** plus `3x` compute.
- **6. GCS Standard Primary (`100 ms` flush = 10 WAL PUTs/s):**
  - *1,000 events/s:* `26.28M` WAL PUTs (`$131.40`), compaction (~`160k` PUTs and `320k` GETs =
    `$0.93`), and `100 GiB` storage (`$2.00`) = **`$134.33/mo`**.
  - *100,000 events/s:* `26.28M` WAL PUTs (`$131.40`, ~`9.8 MiB` per flush), compaction (~`16.04M`
    PUTs = `$80.20` and ~`32.08M` GETs = `$12.83`, assuming 64 MiB L0 SSTs and ~4x write / ~8x read
    object amplification), and `2,048 GiB` storage (`$40.96`) = **`$265.39/mo`**.
- **7. GCS Standard Primary (`10 ms` flush = 100 WAL PUTs/s):**
  - `262.80M` WAL PUTs cost **`$1,314.00/mo`** at both throughput levels, before compaction and
    storage.
  - Without batching (1 PUT per event), GCS Standard Class A fees would reach **`$13,140/mo`** at
    1,000 events/s and **`$1,314,000/mo`** at 100,000 events/s.
- **8. GCS Rapid Zonal WAL (`10 ms`) + GCS Standard SSTs:**
  - *1,000 events/s:* `262.80M` Rapid Class A PUTs (`$296.96`), `1 GiB` Rapid WAL buffer (`$0.11`),
    and GCS Standard compaction and storage (`$2.93`) = **`$300.02/mo`**.
  - *100,000 events/s:* `262.80M` Rapid Class A PUTs (`$296.96`), `30 GiB` Rapid WAL buffer (~5 min
    at `98 MiB/s`, `$3.30`), Rapid GETs (`$1.60`), and GCS Standard compaction and storage
    (`$133.99`) = **`$435.86/mo`**.
- **9. SlateDB Hybrid (100 GiB Hyperdisk Balanced HA WAL + GCS Standard SSTs):**
  - *1,000 events/s:* `100 GiB` Hyperdisk HA (`$16.00`), GCS Standard compaction (`$0.93`), and
    `100 GiB` GCS storage (`$2.00`) = **`$18.93/mo`**.
  - *100,000 events/s:* `100 GiB` Hyperdisk HA (`$16.00`), GCS Standard compaction (`$93.03`), and
    `2,048 GiB` GCS storage (`$40.96`) = **`$149.99/mo`**.

### What drives the bill

1. **Flush interval controls GCS Standard cost, not event volume.** Raising throughput 100x (from
   1,000 to 100,000 events/s) at `100 ms` batching adds only `$131/mo` (`$134` to `$265`). Cutting
   the flush interval from `100 ms` to `10 ms` multiplies the WAL PUT bill by 10x (`$131` to
   `$1,314/mo`).
2. **Hyperdisk Balanced HA avoids cross-zone replication fees on GCP.** On AWS, multi-AZ disk
   durability requires 3-node Raft/VSR and triggers `$5,000–$10,000/mo` in cross-AZ transfer at
   100,000 events/s. On Google Cloud, Hyperdisk Balanced HA replicates across two zones for
   `$426/mo` (or `$16/mo` as a 100 GiB SlateDB WAL) with `$0` network fees. The trade-off is a
   30–120 second failover while GKE moves the pod and reattaches the disk.
3. **Bucket settings can silently multiply GCS bills.** A Multi-Region (`US`) or Dual-Region bucket
   charges `$0.02/GiB` for inter-region replication (`$5,013/mo` at 100,000 events/s). Enabling
   Hierarchical Namespace on a Standard bucket raises Class A request fees by 30%. Use a Regional
   flat-namespace bucket in the same region as GKE.
4. **Larger payloads widen the gap in favor of GCS and Hyperdisk HA.** At 10 KiB per event
   (`977 MiB/s` or `2.45 PiB/mo` at 100,000 events/s), GCS Standard stays around
   `$1,400–$1,800/mo` in compaction PUTs and storage because same-region transfer is free. Three-pod
   cross-zone replication would exceed `$25,000–$50,000/mo` in VPC egress alone, and single-node
   Hyperdisk would need higher provisioned throughput (Hyperdisk Balanced HA supports up to
   `2,400 MiB/s`).
5. **Compute discounts shift cost share toward storage.** 1-year and 3-year Google Cloud Compute
   CUDs reduce GKE `n4` and Autopilot compute by ~20–55%, making storage and API fees a larger part
   of the bill at 100,000 events/s.

## Changes pachinko needs regardless of engine

1. **Add group commit to the Tokio owner loop.**
   In [`crates/pachinko/src/actor.rs`](../../../crates/pachinko/src/actor.rs), `own` currently pops
   and runs one command at a time. Calling `fdatasync` per command limits local disk to roughly
   500–2,000 ops/s, and calling GCS `PUT` per command limits throughput to roughly 10–30 ops/s. To
   keep high throughput with any storage engine, `own` needs to drain a batch of ready commands (up
   to a count or time limit), write them as one WAL frame, `WriteBatch`, or transaction, wait for
   one durable commit, and then send all `oneshot` replies in that batch.
2. **Persist whole-`Queue` outcomes, not only `PocketRecords`.**
   One `PullClaimsFrontPocket`, `Release`, or `Tick` changes `pockets`, `leases`,
   `active_by_consumer`, `shed`, `next_position`, `latest`, and `last_lease_id` alongside the
   pocket's records. Putting persistence only behind the per-pocket
   [`PocketRecords`](../../../crates/libpachinko/src/records.rs) trait cannot guarantee atomic
   lease-end reconciliation ([decision 0020](../../../docs/decisions/0020-held-set-until-lease-ends.md))
   or protect `last_lease_id` from reuse after a crash
   ([decision 0025](../../../docs/decisions/0025-caller-contract.md)). Persistence must wrap the
   whole `Queue` outcome.

## How this report was made and what to trust

This report was written on 2026-12-29/30 from the `pachinko` repository at `355e0be` and primary
upstream documentation, written in plain language following ISO 24495-1:2023 guidelines.

What is verified vs. estimated:

- **Verified directly:** All repository facts and line references at `355e0be`, crate versions and
  licenses (`deny.toml` compatibility and `Cargo.toml`'s `unsafe_code = "forbid"`), `slatedb`'s
  `object_store ^0.14.0` dependency, `object_store`'s `gcp` TLS stack, `heed`'s `unsafe fn open`
  and `OLDAP-2.8` license notice, `redb`'s `5.0.1` API and README benchmark figures, and Google
  Cloud `us-central1` list prices. Every cost total was checked with a Python script.
- **Estimated, not measured:** Latency ranges, steady-state storage sizes, CoW disk headroom
  (`400 GiB` at 1,000 events/s), and LSM compaction multipliers (64 MiB L0 SSTs, ~4x write and ~8x
  read object amplification). None of the storage engines were compiled, benchmarked, or run on live
  Google Cloud infrastructure for this report.

### Primary sources

- **Google Cloud pricing (checked 2026-12-29/30):**
  - [Cloud Storage pricing](https://cloud.google.com/storage/pricing) (Standard Regional
    `$0.000027397`/GiB-hr, Rapid `$0.000150685`/GiB-hr, flat vs. hierarchical Class A/B/C/D fees,
    `$0.02`/GiB inter-region replication, free same-region transfer)
  - [Rapid Bucket documentation](https://docs.cloud.google.com/storage/docs/rapid/rapid-bucket)
    (XML and gRPC write rules, appendable objects)
  - [Compute Engine disk and image pricing](https://cloud.google.com/compute/disks-image-pricing)
    and [Hyperdisk Balanced High Availability docs](https://docs.cloud.google.com/compute/docs/disks/hd-types/hyperdisk-balanced-ha)
    (`3,000` IOPS and `140 MiB/s` free baseline, `$0` cross-zone replication transfer)
  - [Build HA services using synchronously replicated disks](https://docs.cloud.google.com/compute/docs/disks/high-availability-regional-persistent-disk)
  - [Google Kubernetes Engine pricing](https://cloud.google.com/kubernetes-engine/pricing)
    (`$0.10`/hr cluster fee, Autopilot `$0.0445`/vCPU-hr and `$0.0049225`/GiB-hr, CUD and Spot rates)
  - [Compute Engine general-purpose VM pricing](https://cloud.google.com/products/compute/pricing/general-purpose)
    (`n4-standard-2` and `c4a-standard-2` `us-central1` rates)
- **Storage engines and Rust crates (checked 2026-12-29/30):**
  - [SlateDB on crates.io](https://crates.io/crates/slatedb) (`0.18.1`, Apache-2.0,
    `object_store ^0.14.0`), [SlateDB Commonhaus announcement](https://www.commonhaus.org/activity/220.html),
    [SlateDB RFC 0008 (Synchronous Commit)](https://slatedb.io/rfcs/0008-synchronous-commit/),
    [SlateDB RFC 0034 (Local Object Mirroring)](https://github.com/slatedb/slatedb/blob/main/rfcs/0034-local-object-mirroring.md),
    [SlateDB Tuning docs](https://slatedb.io/docs/operations/tuning/)
  - [`object_store` docs](https://docs.rs/object_store) (`gcp` uses `reqwest` + `rustls` +
    `aws-lc-rs`, optional `ring` via `gcp-base`) and
    [`delta-rs#4934`](https://github.com/delta-io/delta-rs/issues/4934) (`LocalFileSystem::with_fsync(true)`
    in `object_store` `0.14`)
  - [Fjall on GitHub](https://github.com/fjall-rs/fjall) (`3.1.13`),
    [Releasing Fjall 3.0](https://fjall-rs.github.io/post/fjall-3/),
    [`fjall-rs/lsm-tree#351`](https://github.com/fjall-rs/lsm-tree/issues/351)
  - [`redb` on GitHub](https://github.com/cberner/redb) (`5.0.1`, `MIT OR Apache-2.0`, README
    benchmarks),
    [`redb::Database` docs](https://docs.rs/redb/latest/redb/struct.Database.html) (`compact`,
    `check_integrity`, `Durability::Immediate`),
    [`redb::StorageBackend` docs](https://docs.rs/redb/latest/redb/trait.StorageBackend.html),
    [`cberner/redb#751`](https://github.com/cberner/redb/issues/751) (no intermediate non-`fsync`
    durability mode)
  - [`meilisearch/heed` on GitHub](https://github.com/meilisearch/heed) (`0.23.1`, `MIT` +
    OpenLDAP license notice, `mdb.master` vs. `mdb.master3`),
    [`heed::EnvOpenOptions` docs](https://docs.rs/heed/latest/heed/struct.EnvOpenOptions.html)
    (`unsafe fn open`, `read_txn_without_tls`),
    [`heed::Env` docs](https://docs.rs/heed/latest/heed/struct.Env.html) (`copy_to_file`,
    `clear_stale_readers`, `unsafe fn resize`),
    [LMDB documentation (py-lmdb)](https://lmdb.readthedocs.io/) (CoW B+tree, `map_size`, `mmap`),
    [`init4tech/mdbx` on GitHub](https://github.com/init4tech/mdbx) (`libmdbx` Apache-2.0 note)
  - [SurrealDB SurrealKV 1.0 benchmark post](https://surrealdb.com/blog/we-are-replacing-rocksdb-with-surrealkv-1-0)
    (Oct 2026 `crud-bench` synchronous durability comparison across RocksDB, SlateDB, Fjall,
    `redb`, and LMDB)
  - [RocksDB Stress Test wiki](https://github.com/meta/rocksdb/wiki/Stress-test),
    [`rocksdb` crate docs](https://docs.rs/crate/rocksdb/latest) (`0.25.0`),
    [`rust-rocksdb` crate docs](https://docs.rs/crate/rust-rocksdb/latest) (`0.55.0`)
  - [Litestream](https://litestream.io/) (`v0.5.x`) and [SQLite](https://www.sqlite.org/)
  - [Taquba on Lib.rs](https://lib.rs/crates/taquba) (SlateDB-backed single-process Rust queue)
