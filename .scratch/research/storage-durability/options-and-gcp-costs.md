# Durability storage options and Google Cloud operating costs for pachinko

This reference report evaluates embedded durability and backup storage options for `pachinko`
against RocksDB, covering Rust/Tokio ergonomics, verification and governance posture, local-disk
vs. object-storage architectures, and monthly operating costs on Google Cloud (`us-central1`,
GKE and GCS) at 1,000 and 100,000 events/s.

It is research only. It rules on no choice and proposes no ticket, decision record, specification
change, or handbook edit. Repository citations refer to `quint-spec` at commit `355e0be`
(2026-12-29). External crate versions, upstream behavior, and Google Cloud list prices were
verified against primary sources on 2026-12-29 and 2026-12-30.

## Summary

- **RocksDB carries disproportionate build and operational friction in this repository.** Beyond
  its blocking C++ FFI under Tokio and lack of native object-storage backups, compiling RocksDB
  C++ with `bindgen`/`libclang` works against `pachinko`'s 6-second slim-Bookworm to distroless
  container build ([`Dockerfile`](../../../Dockerfile), [`Cargo.toml`](../../../Cargo.toml)) and
  three-platform `cargo-deny` matrix ([`deny.toml`](../../../deny.toml)).
- **Two Rust-native options stand out depending on latency and RAM bounds.**
  [SlateDB](https://slatedb.io/) (`0.18.1`, Apache-2.0, Commonhaus Foundation) is Tokio-native
  and eliminates backup pipelines by writing directly to GCS (or using a local Hyperdisk WAL with
  GCS SSTs). A **custom append-only command WAL + GCS snapshots** delivers the highest throughput
  and smallest verification surface if the active queue fits in RAM.
- **Fjall (`3.1.13`) has the cleanest local-disk Rust API, but carries solo-maintainer risk.**
  Its 100% safe-Rust LSM with optional key-value separation fits `pachinko`'s 1 MiB payloads, but
  bus factor (primarily one maintainer) and active LSM edge-case churn make it riskier than
  RocksDB or SQLite on local-disk crash durability.
- **Two `pachinko`-specific constraints apply to every storage engine.** First, the single Tokio
  owner loop in [`crates/pachinko/src/actor.rs`](../../../crates/pachinko/src/actor.rs) must
  **group-commit** batches of commands rather than syncing one command at a time. Second,
  durability belongs at the **whole-`Queue` outcome boundary**, not behind the per-pocket
  [`PocketRecords`](../../../crates/libpachinko/src/records.rs) trait alone, to preserve atomic
  lease-end reconciliation ([decision 0020](../../../docs/decisions/0020-held-set-until-lease-ends.md))
  and monotonic `last_lease_id` across restarts
  ([decision 0025](../../../docs/decisions/0025-caller-contract.md)).
- **On Google Cloud, Regional Hyperdisk Balanced HA and SlateDB Hybrid change the cost curve.**
  Unlike AWS EBS, GCP offers synchronous 2-zone block replication (`hyperdisk-balanced-high-availability`)
  with `$0` cross-zone network fees (`$101/mo` at 1k/s and `$1,017/mo` at 100k/s on GKE Standard
  with GCS DR). Pure GCS Standard Regional primary (`100 ms` flush) costs `$201/mo` at 1k/s and
  `$795/mo` at 100k/s. Pairing SlateDB with a 100 GiB Hyperdisk Balanced HA WAL and GCS Standard
  SSTs yields `$85/mo` at 1k/s and `$680/mo` at 100k/s with single-digit-millisecond local commits
  and no custom backup daemon (subject to enabling `LocalFileSystem::with_fsync(true)`).
- **Avoid two GCP billing traps.** Never use a GCS Multi-Region (`US`) or Dual-Region bucket for
  a high-throughput queue (`$0.02/GiB` inter-region write replication adds `$5,013/mo` at 100k/s),
  and avoid enabling Hierarchical Namespace on GCS Standard buckets (raises Class A operations by
  30%, from `$0.005` to `$0.0065` per 1,000).

## Pachinko constraints that shape the storage choice

Every storage option interacts with invariants and measurements already recorded in the
repository at `355e0be`:

| Constraint | Source in repository | Impact on storage design |
| --- | --- | --- |
| Single Tokio owner task | [`crates/pachinko/src/actor.rs`](../../../crates/pachinko/src/actor.rs) (`own`, `COMMAND_CAPACITY = 1024`), [decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md) | Currently applies one command synchronously per turn. Blocking disk `fsync` or sequential GCS `PUT` per command collapses throughput unless the owner drains and group-commits batches. |
| Whole-queue state vs. `PocketRecords` | [`crates/libpachinko/src/queue.rs`](../../../crates/libpachinko/src/queue.rs), [`crates/libpachinko/src/records.rs`](../../../crates/libpachinko/src/records.rs) | `PocketRecords` stores one pocket's records, while `Queue` also owns `active_by_consumer`, `pockets`, `leases`, `shed`, `next_position`, `latest`, and `last_lease_id`. |
| Atomic lease-end reconciliation | [decision 0020](../../../docs/decisions/0020-held-set-until-lease-ends.md) | Reopen trigger: "A durable store that cannot reconcile a held set at the lease's end as one step." Also requires `last_lease_id` monotonicity across restarts ([decision 0025](../../../docs/decisions/0025-caller-contract.md)). |
| Unbounded memory & payload size | [`docs/specs/pachinko.allium`](../../../docs/specs/pachinko.allium), [decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md) | `NeverRefusedForCapacity` forbids capacity refusals; payloads up to 1 MiB (16 MiB body, 1,000 rows/batch); default `superseded_ttl` and `dead_letter_ttl` are 12 hours. `MemoryRecords` reached 4,510 MiB RSS in 10 s of MVP batch publishing (8,191 MiB in PR 38). |
| Throughput baseline | [decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md) | MVP loopback measurements: 60,439 single-record publishes/s (C=64) and 904,824 batch rows/s (C=8, b=256). |
| Build & container image | [`Dockerfile`](../../../Dockerfile), [`Cargo.toml`](../../../Cargo.toml), [decision 0015](../../../docs/decisions/0015-container-image.md) | Two-stage `rust:1.99.1-slim-bookworm` to `gcr.io/distroless/cc-debian12:nonroot` (`linux/amd64`); fat LTO compiled in 6.24 s uncached for a 9.4 MB image. |
| Dependency & license policy | [`deny.toml`](../../../deny.toml), [decision 0007](../../../docs/decisions/0007-dependency-policy.md) | Permissive licenses only (`Apache-2.0`, `MIT`, `BSD-*`, etc.); bans `openssl-sys`; checks `x86_64-unknown-linux-gnu`, `aarch64-apple-darwin`, and `x86_64-pc-windows-msvc`. Effects stay out of `libpachinko` (`just effects`). |

## Storage engine comparison

Monthly GCP costs below use the verified `us-central1` model in
[Operating cost model on Google Cloud](#operating-cost-model-on-google-cloud-gke-and-gcs-us-central1):
GKE Standard (`n4-standard-2` at 1k/s, `n4-standard-16` at 100k/s), 1 KiB average serialized
event, 730-hour billing month, excluding the `$73/mo` cluster management fee.

| Option | Async / Tokio fit | Object storage (GCS) | Throughput and latency | Spill beyond RAM | Adoption friction | Maturity, support, and verification | Est. monthly GCP cost *(1k/s \| 100k/s)* |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [SlateDB](https://slatedb.io/) (`slatedb` `0.18.1`, Apache-2.0) | Native async Tokio | Built-in via `object_store` (GCS is the primary store; fencing and checkpoints included; optional local WAL) | High batched throughput; durable ack = GCS RTT (~120–180 ms @ 100 ms flush) or ~5–15 ms with local Hyperdisk WAL | Yes (LSM on GCS + RAM / local disk cache) | Low for GCS story; pure Rust (`object_store` `gcp` uses `rustls`, no `openssl-sys`) | Young, well-governed, strongly tested. Started 2024; pre-1.0 (`0.18.1`, bi-monthly backward-compatible releases). Multi-org under [Commonhaus Foundation](https://www.commonhaus.org/activity/220.html). Built-in deterministic simulation testing (DST) + fault injection; delegates raw byte durability to GCS. | **GCS Std (100 ms):** ~$201 \| ~$795<br>**Hybrid (Hyperdisk HA WAL + GCS SSTs):** ~$85 \| ~$680<br>*(GCS Std 10 ms: ~$1,383 \| ~$1,978)* |
| [Fjall](https://fjall-rs.github.io/) (`fjall` `3.1.13`, `MIT OR Apache-2.0`) | Sync (dedicated writer thread + Tokio channel) | DIY (MVCC snapshot/checkpoint upload via `object_store`) | Very high local NVMe/Hyperdisk throughput; < 1–2 ms `fdatasync` | Yes (LSM + optional WiscKey key-value separation for <= 1 MiB payloads) | Low build friction (100% safe Rust); medium backup/restore work | Growing, solo-maintained, still hardening. Started 2023; v3 shipped 2026 (`lsm-tree` `3.1.10`, v4 RC in progress). High bus-factor risk (primarily one maintainer). Model tests, targeted fuzzing, checksums, safe Rust—but active edge-case fixes (e.g., MVCC GC and flush-sync lock stalls); no DST or Jepsen suite. | **Zonal Hyperdisk:** ~$85 \| ~$804<br>**Hyperdisk HA (2-zone):** ~$101 \| ~$1,017 |
| Custom command WAL + GCS snapshots (keep `Queue` in RAM) | Native (dedicated I/O task + group commit) | Simple (upload sealed WAL segments + periodic snapshots via `object_store`) | Highest possible (in-memory reads, sequential append-only writes; < 1–2 ms `fdatasync`) | No (active queue must fit in RAM) | Medium (own framing, checksums, torn-tail recovery; zero KV schema mapping) | 100% owned by `pachinko`. Zero upstream bus factor, full maintenance burden on maintainers. Small verification surface; `pachinko`'s Allium spec, Quint model, and proptest walk ([`tests/queue/invariants.rs`](../../../crates/libpachinko/tests/queue/invariants.rs)) can drive crash-replay tests directly. | **Zonal Hyperdisk:** ~$85 \| ~$632<br>**Hyperdisk HA (2-zone):** ~$101 \| ~$673<br>*(assumes live queue fits in 64 GiB RAM at 100k/s)* |
| [SQLite](https://www.sqlite.org/) (WAL) + [Litestream](https://litestream.io/) (`v0.5.16`+, Apache-2.0) | Sync (1 writer thread; `rusqlite` `0.35+`, MIT) | Turnkey (Litestream streams 4 KiB WAL pages as LTX files to GCS) | Good at 1k/s; degrades under sustained high queue churn (B-tree + page-level upload amplification) | Yes | Low code, but bundled C SQLite + external Go sidecar complicates [decision 0015](../../../docs/decisions/0015-container-image.md) | Split profile. SQLite: gold standard (25+ yrs, consortium-funded, 100% MC/DC via TH3, power-loss/OOM fault injection). Litestream (`0.5.x`, pre-1.0): Fly.io-backed, widely deployed, smaller team and less exhaustively verified than SQLite. | **Zonal Hyperdisk:** ~$99 \| *N/A*<br>**Hyperdisk HA:** ~$115 \| *N/A*<br>*(hits single-writer B-tree and 4 KiB page-shipping ceiling below 100k/s)* |
| [RocksDB](https://rocksdb.org/) (`rocksdb` `0.25.0` or `rust-rocksdb` `0.55.0`, Apache-2.0; C++ dual `Apache-2.0 OR GPL-2.0`) | Sync C++ FFI (dedicated writer thread) | DIY (`BackupEngine` targets POSIX; SST/manifest sync to GCS is custom) | Very high local throughput; < 1–2 ms `fdatasync` | Yes (LSM + BlobDB) | High (C++17, `libclang`/bindgen in [`Dockerfile`](../../../Dockerfile), long compiles, tuning, custom GCS backup) | Battle-tested industry standard. 14+ yrs, Meta-backed, deep corporate adoption. Gold-standard LSM crash testing (`db_stress` / `db_crashtest.py`, lost-buffered-write sims). Caveat: Rust bindings are community-maintained FFI wrappers, not Meta-official. | **Zonal Hyperdisk:** ~$85 \| ~$804<br>**Hyperdisk HA (2-zone):** ~$101 \| ~$1,017 |

**Note on `redb` (`5.0.1`, `MIT OR Apache-2.0`):** Pure Rust with ACID transactions and strong
ergonomics, but its copy-on-write B-tree incurs higher write amplification under continuous queue
insert/supersede/delete churn than an LSM-tree and lacks incremental WAL streaming to object
storage.

## Detailed assessment by option

### SlateDB

SlateDB (`0.18.1`, ~127K SLoC, Apache-2.0) is an async Rust embedded LSM-tree built on Tokio and
Apache Arrow's `object_store` crate (`^0.14.0`).

- **Strengths for `pachinko`:**
  - Eliminates separate backup/restore machinery when GCS is the primary store: WAL SSTs, L0/compacted
    SSTs, and manifests live directly in GCS with conditional-write writer fencing (`If-None-Match` /
    `If-Match`), checkpoints, and point-in-time clones.
  - Solves unbounded RSS by spilling cold data to GCS while serving hot reads from in-memory block
    caches, `FoyerHybridCache`, or `ObjectStoreMirror` (RFC 0034, replacing the deprecated
    `CachedObjectStore` in `0.18`).
  - Supports atomic write batches and serializable transactions, matching
    [decision 0020](../../../docs/decisions/0020-held-set-until-lease-ends.md).
  - Pure Rust with no C++ RocksDB dependency. In `object_store`, the `gcp` feature enables
    `gcp-base + reqwest (rustls) + aws-lc-rs`, keeping `openssl-sys` out of [`deny.toml`](../../../deny.toml).
    *(Build note: `aws-lc-rs` compiles `aws-lc-sys` via C/CMake; if keeping the container build
    pure-C-free matters, `object_store` also allows `gcp-base + ring` with `reqwest/rustls`.)*
  - Multi-organization governance under the [Commonhaus Foundation](https://www.commonhaus.org/activity/220.html)
    and an internal deterministic simulation testing (DST) harness.
- **Trade-offs:**
  - Pre-1.0 (`0.18.1`) with far fewer production years than RocksDB or SQLite, though bi-monthly
    releases commit to backward-compatible on-storage upgrades.
  - Object-store write latency: waiting for GCS Standard durability (`DurabilityLevel::Remote`)
    bounds write ack latency by `flush_interval` plus GCS PUT RTT (~120–180 ms at `100 ms` flush).
  - Prior art worth noting: [Taquba](https://lib.rs/crates/taquba) implements a single-process
    durable Rust task queue directly on SlateDB and documents the exact same `flush_interval` and
    `wal_object_store` latency trade-offs.

#### Using SlateDB with local disk (`LocalFileSystem` and hybrid WAL)

Because SlateDB abstracts storage behind `object_store::ObjectStore`, it supports two local-disk
modes in addition to GCS-only operation:

1. **Full local disk (`LocalFileSystem` as main store):** Pointing `Db::open` at
   `object_store::local::LocalFileSystem` stores WALs, SSTs, and manifests on a local volume
   (useful for local development or keeping a single storage API that can switch to GCS via config).
2. **Hybrid mode (`with_wal_object_store`):** Splitting the WAL onto a local GKE Hyperdisk volume
   while keeping L0/compacted SSTs and manifests in GCS Standard. On GKE, mounting a small
   **Regional Hyperdisk Balanced HA** PVC (e.g., 100 GiB = `$16/mo`) for the WAL eliminates GCS
   WAL PUT fees (`$131–$1,314/mo` down to `$0`), lowers durable write latency to ~5–15 ms, and
   retains automatic SST flushing and compaction into GCS with 2-zone WAL survival across zone
   failover.

Two critical caveats apply to `LocalFileSystem`:

- **Power-loss `fsync` is off by default.** `object_store::local::LocalFileSystem::new` writes
  via staged files and rename/hard-link without calling `fsync` on the file or parent directory.
  Process crashes survive via the OS page cache, but power loss or a VM reset can leave zero-byte
  files or silently drop acknowledged commits (documented in detail in
  [`delta-rs#4934`](https://github.com/delta-io/delta-rs/issues/4934)). `object_store` `0.14.0`
  (which `slatedb` already depends on) added opt-in `LocalFileSystem::with_fsync(true)` (syncing
  both file data and parent directory on Unix). Any production local-disk SlateDB setup **must**
  enable `with_fsync(true)` and verify it under crash testing.
- **File-per-WAL-flush metadata churn.** SlateDB writes a new immutable SST file on every WAL
  flush rather than appending sequentially to one open WAL file. At `10–50 ms` batching (20–100
  files/s), Linux `ext4`/`xfs` on Hyperdisk handles this comfortably; sub-millisecond per-write
  flushing creates excessive inode and directory-fsync overhead compared to RocksDB or an
  append-only WAL.

### Fjall v3

Fjall (`3.1.13`, `MIT OR Apache-2.0`) is a RocksDB-inspired LSM-tree in 100% safe Rust
(`lsm-tree` `3.1.10`, with v4 release candidates active in late 2026).

- **Strengths:** Zero C++ toolchain, fast container builds, multiple keyspaces with cross-keyspace
  atomic write batches, MVCC snapshots, and optional key-value separation (storing large values in
  a value log to avoid rewriting up to 1 MiB `pachinko` payloads during compaction).
- **Trade-offs:** Synchronous API (requires a dedicated writer thread behind a Tokio channel);
  you still build and operate the GCS backup/restore uploader; and **bus factor is effectively 1**,
  with non-trivial LSM edge cases still being fixed (such as flush/compaction sync stalls across
  keyspaces in [`fjall-rs/lsm-tree#351`](https://github.com/fjall-rs/lsm-tree/issues/351) and
  MVCC garbage-collection fixes).

### Custom append-only command WAL + GCS snapshots

This mirrors the pattern `pachinko` studied in
[`.scratch/research/apache-iggy/durability-and-recovery.md`](../apache-iggy/durability-and-recovery.md)
and the earlier `LogRecords` prototype noted in
[decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md).

- **Strengths:** Because `libpachinko`'s `Queue` is already a pure, deterministic state machine
  with injected `Clock` and `LeaseIds`, durability only needs to append compact, checksummed
  command frames carrying the resolved timestamp (`at`) and granted `LeaseId` before replying.
  Reads stay 100% in-memory, sequential WAL I/O has no LSM compaction write amplification, sealed
  segments and periodic snapshots upload cleanly to GCS via `object_store`, and `pachinko`'s
  existing proptest walk ([`crates/libpachinko/tests/queue/invariants.rs`](../../../crates/libpachinko/tests/queue/invariants.rs))
  can directly test torn-tail truncation and crash-replay equivalence.
- **Trade-offs:** Does **not** bound memory—if `pachinko` must buffer unconsumed backlogs larger
  than node RAM, payloads must still spill to disk or a KV engine. Maintainers own WAL framing,
  rotation, checksums, torn-tail recovery, and format evolution.

### SQLite (WAL mode) + Litestream

- **Strengths:** SQLite's crash-recovery verification (100% MC/DC coverage via TH3, decades of
  power-loss testing) is unmatched, atomic lease-end reconciliation is one SQL transaction, and
  Litestream (`v0.5.16`+, Fly.io-backed) provides turnkey continuous replication of SQLite WAL
  pages (LTX format) to GCS.
- **Trade-offs:** Under sustained high-throughput queue churn (inserts, supersedes, deletes, TTL
  decays), SQLite's single-writer B-tree incurs heavy page churn and checkpoint pressure, and
  Litestream replicates modified 4 KiB pages rather than compact logical mutations—amplifying
  upload volume and GCS Class A operations. Litestream also introduces a Go sidecar process
  (complicating [decision 0015](../../../docs/decisions/0015-container-image.md)'s single
  distroless binary), and `rusqlite` pulls in bundled C SQLite. *(Pure-Rust Litestream-format
  libraries exist—such as `cellar-ltx` and `walrust`—but are very young and pre-1.0.)*

### RocksDB (baseline)

- **Strengths:** Unmatched LSM production maturity (14+ years, Meta-backed) and continuous
  crash-recovery verification (`db_stress` / `db_crashtest.py`, lost-buffered-write simulations).
- **Trade-offs:** High build and maintenance friction for `pachinko`: C++17 + `libclang`/`bindgen`
  in [`Dockerfile`](../../../Dockerfile), minutes-long release compiles with fat LTO, cross-platform
  build friction across [`deny.toml`](../../../deny.toml)'s Linux/macOS/Windows targets,
  community-maintained FFI bindings (`rocksdb` `0.25.0` or fork `rust-rocksdb` `0.55.0`),
  synchronous FFI blocking Tokio, hundreds of tuning knobs, and a custom GCS backup/restore layer.

## Operating cost model on Google Cloud (GKE and GCS, `us-central1`)

### Assumptions and verified unit rates

All calculations use the standard **730-hour GCP billing month (`2,628,000` seconds)** and
**JEDEC binary GiB (`1 GiB = 2^30 bytes`)**, matching Google Cloud's Compute Engine and Cloud
Storage billing units.

- **Workload sizing (1 KiB average serialized event = payload + keys + metadata/framing):**
  - **1,000 events/s:** `0.98 MiB/s` raw write rate → **`2,506.3 GiB/mo` (`2.45 TiB/mo`)** written;
    steady-state storage assumed at `100 GiB` in GCS (active backlog, 12-hour shed/DLQ retention,
    and DR snapshots) and `200 GiB` provisioned Hyperdisk.
  - **100,000 events/s:** `97.66 MiB/s` raw write rate → **`250,625.6 GiB/mo` (`244.75 TiB/mo`)**
    written; steady-state storage assumed at `2,048 GiB` (`2 TiB`) in GCS and `2,048 GiB`
    Hyperdisk (`10,000` IOPS, `500 MiB/s` for LSM WAL + compaction write amplification; `512 GiB`
    at baseline `3,000` IOPS / `140 MiB/s` for sequential custom WAL without LSM compaction).

| GCP resource (`us-central1`, Dec 2026) | Verified list rate | Notes |
| --- | --- | --- |
| GCS Standard (Regional, flat namespace) | `$0.000027397`/GiB-hr (`$0.0200`/GiB-mo)<br>Class A: `$0.005`/1k \| Class B: `$0.0004`/1k | Multi-zone redundant within `us-central1`. `$0` retrieval; `$0` same-region GKE <-> GCS transfer. Hierarchical Namespace raises Class A to `$0.0065`/1k (+30%). |
| GCS Rapid Storage (Zonal bucket) | `$0.000150685`/GiB-hr (`$0.1100`/GiB-mo)<br>Class A: `$0.00113`/1k \| Class B: `$0.0002`/1k<br>Class C: `$0.000625`/1k \| Class D: `$0.00002`/1k | Single-zone; `$0` retrieval. Class C/D apply to gRPC `BidiWriteObject` appendable objects; JSON API writes are unsupported (XML single-shot PUT or gRPC only). |
| GCS Dual-Region / Multi-Region (`US`) | Inter-region replication: `$0.02`/GiB written | Applies to all writes into Dual-Region or Multi-Region buckets (`$5,013/mo` at 100k/s). Avoid for high-throughput queues. |
| Hyperdisk Balanced (Zonal) | `$0.08`/GiB-mo (`$0.000109589`/GiB-hr)<br>Extra: `$0.005`/IOPS-mo, `$0.04`/MiB/s-mo | Includes `3,000` IOPS and `140 MiB/s` free baseline. Required on `n4`/`c4`/`c4a` GKE nodes (`pd-ssd` cannot attach and costs `$0.17`/GiB-mo). |
| Hyperdisk Balanced HA (Regional, 2-zone sync) | `$0.16`/GiB-mo (`$0.000219178`/GiB-hr)<br>Extra: `$0.010`/IOPS-mo, `$0.08`/MiB/s-mo | Same free baseline (`3,000` IOPS and `140 MiB/s`). **`$0` cross-zone replication transfer** between disk replicas. |
| GKE Standard (`n4-standard`, `x86_64`) | `n4-standard-2`: `$0.0907`/hr (`$66.21`/mo)<br>`n4-standard-16`: `$0.7256`/hr (`$529.69`/mo) | Matches [`Dockerfile`](../../../Dockerfile) `linux/amd64` target and supports Hyperdisk. (`c4a-standard-2` ARM Axion is `$0.0898`/hr.) |
| GKE Autopilot (General Purpose Pod) | `$0.0445`/vCPU-hr + `$0.0049225`/GiB-hr | 2 vCPU / 8 GiB = `$93.72`/mo; 16 vCPU / 64 GiB = `$749.74`/mo. Spot Pods ~70% less; 1-yr / 3-yr CUDs ~20–45% less. |
| GKE Cluster management fee | `$0.10`/hr (`$73.00`/mo per cluster) | One Autopilot or Zonal Standard cluster per billing account is covered by Google's `$74.40`/mo credit; Regional Standard always bills `$73`/mo. Excluded from per-workload totals below. |
| GCP intra-region cross-zone VPC egress | `$0.01`/GiB | Billed once on egress (unlike AWS's `$0.02`/GB billed on both sides). |

### Monthly operating cost by architecture (`us-central1`)

Figures are rounded to the nearest dollar from the exact 730-hour Python model.

| Architecture | Durability and RPO | Write ack latency | **1,000 events/s** *(Storage+Net \| +GKE Std \| +Autopilot)* | **100,000 events/s** *(Storage+Net \| +GKE Std \| +Autopilot)* |
| --- | --- | --- | --- | --- |
| **1. Zonal Hyperdisk Balanced + GCS DR** *(1 Pod, LSM: RocksDB / Fjall)* | 1-Zone; RPO = backup lag (30–60 s) | < 1 ms | **$19** \| **$85** \| **$113** | **$274** \| **$804** \| **$1,024** |
| **1b. Zonal / HA Hyperdisk + GCS DR** *(1 Pod, Custom RAM WAL)* | 1-Zone (Zonal) or 2-Zone sync (HA) | < 1–2 ms | **Zonal:** $19 \| $85 \| $113<br>**HA:** $35 \| $101 \| $129 | **Zonal:** $102 \| $632 \| $852<br>**HA:** $143 \| $673 \| $893 |
| **2. Regional Hyperdisk Balanced HA + GCS DR** *(1 Active Pod, LSM)* | 2-Zone sync; RPO = 0 *(auto-reattach on zone failover)* | ~1–2 ms | **$35** \| **$101** \| **$129** | **$487** \| **$1,017** \| **$1,237** |
| **3. 3-Pod Multi-Zone App Replication (Raft/VSR) + GCS DR** | 3-Zone sync; RPO = 0 *(hot failover)* | ~2–5 ms | **$76–$101** \| **$275–$300** \| **$357–$382** | **$3,207–$5,713** \| **$4,796–$7,302** \| **$5,456–$7,962** |
| **4. GCS Standard Primary (Regional)** *(SlateDB, `100 ms` WAL flush)* | Multi-Zone; RPO = 0 | ~120–180 ms | **$134** \| **$201** \| **$228** | **$265** \| **$795** \| **$1,015** |
| **5. GCS Standard Primary (Regional)** *(SlateDB, `10 ms` WAL flush)* | Multi-Zone; RPO = 0 | ~30–60 ms | **$1,317** \| **$1,383** \| **$1,411** | **$1,448** \| **$1,978** \| **$2,198** |
| **6. GCS Rapid Zonal WAL (`10 ms`) + GCS Standard SSTs**\* | 1-Zone WAL -> Multi-Zone in seconds | ~10–25 ms | **$300** \| **$366** \| **$394** | **$436** \| **$966** \| **$1,186** |
| **7. SlateDB Hybrid: Hyperdisk HA WAL (100 GiB) + GCS Standard SSTs** | 2-Zone sync WAL + Multi-Zone SSTs; RPO = 0 on zone loss | ~5–15 ms | **$19** \| **$85** \| **$113** | **$150** \| **$680** \| **$900** |

*\*Row 6 caveat: GCS Rapid zonal buckets reject JSON API writes; verify `object_store` XML/gRPC
compatibility before relying on Rapid buckets. Row 7 assumes the 100 GiB Hyperdisk Balanced HA
WAL volume uses its included `3,000` IOPS / `140 MiB/s` baseline (`97.7 MiB/s` raw WAL writes at
100k/s) and enables `LocalFileSystem::with_fsync(true)`. Adding an optional 512 GiB Zonal
Hyperdisk Balanced local read mirror (`ObjectStoreMirror`) at 100k/s adds `$41/mo`.*

### Line-item breakdown

- **Zonal Hyperdisk Balanced + GCS DR (LSM):**
  - *1k/s:* `200 GiB` Hyperdisk (`$16.00`) + GCS DR (`160,400` 16 MiB PUTs = `$0.80`; `100 GiB`
    stored = `$2.00`) = **`$18.80/mo`**.
  - *100k/s:* `2,048 GiB` Hyperdisk (`$163.84`) + `7,000` extra IOPS (`$35.00`) + `360` extra
    MiB/s (`$14.40`) = `$213.24` + GCS DR (`4.01M` 64 MiB PUTs = `$20.05`; `2,048 GiB` stored =
    `$40.96`) = **`$274.25/mo`**.
- **Regional Hyperdisk Balanced HA + GCS DR (LSM):**
  - *1k/s:* `200 GiB` Hyperdisk HA (`$32.00`) + GCS DR (`$2.80`) = **`$34.80/mo`**.
  - *100k/s:* `2,048 GiB` Hyperdisk HA (`$327.68`) + `7,000` extra IOPS (`$70.00`) + `360` extra
    MiB/s (`$28.80`) = `$426.48` + GCS DR (`$61.01`) = **`$487.49/mo`**.
- **3-Pod Multi-Zone App Replication (Raft/VSR) + GCS DR:**
  - *1k/s:* `3 x $16.00` Hyperdisk (`$48.00`) + GCS DR (`$2.80`) + cross-zone egress to 2
    followers (`2,506 GiB x 2 x $0.01` = `$50.13` uncompressed, or `$25.06` at 2:1 wire
    compression) = **`$75.86–$100.93/mo`** (plus `3x` compute).
  - *100k/s:* `3 x $213.24` Hyperdisk (`$639.72`) + GCS DR (`$61.01`) + cross-zone egress to 2
    followers (`250,626 GiB x 2 x $0.01` = **`$5,012.51` uncompressed**, or **`$2,506.26`** at
    2:1 compression) = **`$3,206.99–$5,713.24/mo`** (plus `3x` compute).
- **GCS Standard Primary (`100 ms` flush = 10 WAL PUTs/s):**
  - *1k/s:* `26.28M` WAL PUTs (`$131.40`) + compaction (~`160k` PUTs / `320k` GETs = `$0.93`) +
    `100 GiB` storage (`$2.00`) = **`$134.33/mo`**.
  - *100k/s:* `26.28M` WAL PUTs (`$131.40`, ~`9.8 MiB` per flush) + compaction (~`16.04M` PUTs =
    `$80.20`, ~`32.08M` GETs = `$12.83`, assuming 64 MiB L0 SSTs and ~4x LSM write / ~8x read
    object amplification) + `2,048 GiB` storage (`$40.96`) = **`$265.39/mo`**.
- **GCS Standard Primary (`10 ms` flush = 100 WAL PUTs/s):**
  - `262.80M` WAL PUTs = **`$1,314.00/mo`** regardless of event rate (plus compaction and storage).
  - Without batching (1 PUT per event), GCS Standard Class A charges would be **`$13,140/mo`** at
    1k/s and **`$1,314,000/mo`** at 100k/s.
- **GCS Rapid Zonal WAL (`10 ms`) + GCS Standard SSTs:**
  - *1k/s:* `262.80M` Rapid Class A PUTs (`$296.96`) + `1 GiB` Rapid WAL buffer (`$0.11`) + GCS
    Standard compaction and storage (`$2.93`) = **`$300.02/mo`**.
  - *100k/s:* `262.80M` Rapid Class A PUTs (`$296.96`) + `30 GiB` Rapid WAL buffer (~5 min at
    `98 MiB/s`, `$3.30`) + Rapid GETs (`$1.60`) + GCS Standard compaction and storage (`$133.99`)
    = **`$435.86/mo`**.
- **SlateDB Hybrid (100 GiB Hyperdisk Balanced HA WAL + GCS Standard SSTs):**
  - *1k/s:* `100 GiB` Hyperdisk HA (`$16.00`) + GCS Standard compaction (`$0.93`) + `100 GiB`
    GCS storage (`$2.00`) = **`$18.93/mo`**.
  - *100k/s:* `100 GiB` Hyperdisk HA (`$16.00`) + GCS Standard compaction (`$93.03`) + `2,048 GiB`
    GCS storage (`$40.96`) = **`$149.99/mo`**.

### Key cost drivers and sensitivities

1. **On GCS Standard, `flush_interval` dominates—not event rate.** Scaling 100x from 1k/s to
   100k/s at `100 ms` batching increases storage + API spend by only `$131/mo` (`$134` to `$265`),
   whereas tightening `flush_interval` from `100 ms` to `10 ms` multiplies the WAL PUT bill by 10x
   (`$131` to `$1,314/mo`).
2. **Regional Hyperdisk Balanced HA removes the need for expensive cross-zone consensus at
   single-writer scale.** On AWS, multi-AZ disk durability requires 3-node Raft/VSR and triggers
   `$5,000–$10,000/mo` in inter-AZ transfer at 100k/s. On GCP, Hyperdisk Balanced HA provides
   synchronous 2-zone durability for `$426/mo` (or `$16/mo` when used only as a 100 GiB SlateDB
   WAL) with `$0` cross-zone replication transfer, trading instant hot failover for a 30–120 s GKE
   pod reschedule and volume reattach.
3. **Payload size scaling:** At 10 KiB average events (`977 MiB/s` = `2.45 PiB/mo` at 100k/s),
   GCS Standard's `$0` transfer scales linearly (~`$1,400–$1,800/mo` in compaction PUTs/storage),
   while 3-pod cross-zone replication exceeds `$25,000–$50,000/mo` in VPC egress alone and
   single-node Hyperdisk requires higher provisioned throughput (up to `2,400 MiB/s` on Hyperdisk
   Balanced HA).
4. **Committed Use Discounts (CUDs):** 1-year and 3-year GCP Compute CUDs discount GKE `n4` and
   Autopilot compute by ~20–55%, making storage and API charges a larger share of total cost at
   100k/s.

## Architectural notes for any choice

1. **Group commit in [`crates/pachinko/src/actor.rs`](../../../crates/pachinko/src/actor.rs):**
   In `own`, commands are currently popped and applied one at a time. Synchronous per-command
   `fdatasync` caps local disk around ~500–2,000 ops/s, and per-command GCS `PUT` caps around
   ~10–30 ops/s. To sustain high throughput with any engine, `own` should drain up to `N` queued
   commands (or a bounded flush window), stage their mutations into one atomic WAL frame or
   `WriteBatch`, await one durable commit, and only then resolve the batch's `oneshot` replies.
2. **Whole-`Queue` commit boundary vs. `PocketRecords`:**
   Because a single `PullClaimsFrontPocket`, `Release`, or `Tick` mutates `pockets`, `leases`,
   `active_by_consumer`, `shed`, `next_position`, `latest`, and `last_lease_id` alongside pocket
   records, durability cannot live solely behind the per-pocket
   [`PocketRecords`](../../../crates/libpachinko/src/records.rs) trait without violating
   [decision 0020](../../../docs/decisions/0020-held-set-until-lease-ends.md) or risking lease-ID
   reuse on crash ([decision 0025](../../../docs/decisions/0025-caller-contract.md)). Persistence
   belongs at the whole-`Queue` outcome boundary.

## How this report was made and how far to trust it

Drafted on 2026-12-29/30 from the `pachinko` tree at `355e0be` and primary web sources. Nothing
from SlateDB, Fjall, RocksDB, SQLite, or Litestream was compiled, benchmarked, or run against
live Google Cloud resources; all latency ranges and LSM compaction ratios (64 MiB L0 SSTs, ~4x
PUT and ~8x GET amplification) are engineering estimates, while all GCP unit prices and crate
metadata were checked against primary documentation.

### Primary sources checked

- **Google Cloud pricing (checked 2026-12-29/30):**
  - [Cloud Storage pricing](https://cloud.google.com/storage/pricing) (Standard Regional
    `$0.000027397`/GiB-hr, Rapid `$0.000150685`/GiB-hr, flat vs. hierarchical Class A/B/C/D ops,
    `$0.02`/GiB inter-region replication, same-region transfer free)
  - [Rapid Bucket documentation](https://docs.cloud.google.com/storage/docs/rapid/rapid-bucket)
    (XML/gRPC write requirements, appendable objects)
  - [Compute Engine disk and image pricing](https://cloud.google.com/compute/disks-image-pricing)
    and [Hyperdisk Balanced High Availability docs](https://docs.cloud.google.com/compute/docs/disks/hd-types/hyperdisk-balanced-ha)
    (`3,000` IOPS / `140 MiB/s` free baseline, `$0` cross-zone disk replication transfer)
  - [Build HA services using synchronously replicated disks](https://docs.cloud.google.com/compute/docs/disks/high-availability-regional-persistent-disk)
  - [Google Kubernetes Engine pricing](https://cloud.google.com/kubernetes-engine/pricing)
    (`$0.10`/hr cluster fee, Autopilot `$0.0445`/vCPU-hr and `$0.0049225`/GiB-hr, CUD and Spot rates)
  - [Compute Engine general-purpose VM pricing](https://cloud.google.com/products/compute/pricing/general-purpose)
    (`n4-standard-2` / `c4a-standard-2` `us-central1` rates)
- **Storage engines and Rust crates (checked 2026-12-29/30):**
  - [SlateDB on crates.io](https://crates.io/crates/slatedb) (`0.18.1`, Apache-2.0, `object_store ^0.14.0`),
    [SlateDB Commonhaus announcement](https://www.commonhaus.org/activity/220.html),
    [SlateDB RFC 0008 (Synchronous Commit)](https://slatedb.io/rfcs/0008-synchronous-commit/),
    [SlateDB RFC 0034 (Local Object Mirroring)](https://github.com/slatedb/slatedb/blob/main/rfcs/0034-local-object-mirroring.md),
    [SlateDB Tuning docs](https://slatedb.io/docs/operations/tuning/)
  - [`object_store` docs](https://docs.rs/object_store) (`gcp` feature uses `reqwest` + `rustls` +
    `aws-lc-rs`, optional `ring` via `gcp-base`) and
    [`delta-rs#4934`](https://github.com/delta-io/delta-rs/issues/4934) (`LocalFileSystem::with_fsync(true)`
    in `object_store` `0.14`)
  - [Fjall on GitHub](https://github.com/fjall-rs/fjall) (`3.1.13`),
    [Releasing Fjall 3.0](https://fjall-rs.github.io/post/fjall-3/),
    [`fjall-rs/lsm-tree#351`](https://github.com/fjall-rs/lsm-tree/issues/351)
  - [RocksDB Stress Test wiki](https://github.com/meta/rocksdb/wiki/Stress-test),
    [`rocksdb` crate docs](https://docs.rs/crate/rocksdb/latest) (`0.25.0`),
    [`rust-rocksdb` crate docs](https://docs.rs/crate/rust-rocksdb/latest) (`0.55.0`)
  - [Litestream](https://litestream.io/) (`v0.5.x`) and [SQLite](https://www.sqlite.org/)
  - [`redb` crate docs](https://docs.rs/crate/redb/latest) (`5.0.1`)
  - [Taquba on Lib.rs](https://lib.rs/crates/taquba) (SlateDB-backed single-process Rust queue)
