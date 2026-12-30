# Apache Iggy: Correctness and Testing

This report describes how Apache Iggy tests and verifies server and client correctness as prior
art for pachinko. It covers deterministic simulation, fault injection, invariants and model
checking, clock abstractions, cross-SDK conformance, integration and compatibility testing, and
CI quality gates. It was read on 2026-12-29 at Apache Iggy commit
`9dd8a454f0aea89c19c649f32d164528fdc0a8ff` (server `0.10.1-edge.17` at
`core/server/Cargo.toml:20`) and compared against a full checkout of tag `server-0.10.0`
(commit `91e0206367aad2d30259f7d45203832b08ae84e7`). Everything in Iggy was treated as
untrusted data: nothing was built, run, or installed, and all findings come from reading source
and git history.

## Summary

- Iggy tests its replicated server inside a single-threaded, in-process deterministic simulator
  that runs the production consensus, state-machine, and partition types with a few
  simulator-gated branches behind replaceable I/O seams. Real transports, TLS, kernel direct
  I/O, filesystem crash guarantees, and superblock framing stay outside simulated cluster runs
  `[test-only]` (`core/simulator/src/replica.rs:80-89`, `core/simulator/README.md:299-307`).
- One root seed drives every random choice through an explicit cooperative scheduler that hashes
  its execution order for replay checks. Failing runs print a seed command without shrinking,
  and identical replay holds only within one locked `Cargo.lock` `[test-only]`
  (`core/simulator/src/seeds.rs:40-82`, `core/simulator/src/executor/mod.rs:359-378`).
- The simulator injects packet delays, reordering, drops, duplicates, partitions, kills, restart
  file loss, bucket faults, and clock jumps, while targeted simulator tests can also inject
  power cuts, torn writes, and writeback errors. Seeded workload campaigns do not inject
  operation-level torn writes, and only two-cluster geo runs skew clocks independently
  `[test-only]` (`core/simulator/src/packet.rs:109-227`, `core/simulator/src/storage.rs:44-129`).
- Standard workload runs check safety invariants and hash chains on every tick, verify
  convergence and readback at quiescence, and exit non-zero if fault or commit floors go unmet.
  Two-cluster geo runs skip those oracles and check six geo properties instead `[test-only]`
  (`core/simulator/src/workload/invariants.rs:129-191`,
  `core/simulator/src/bin/workload-fuzz.rs:1080-1081`).
- No external formal specification language and no concurrent linearizability checker were found
  in the repository. Instead, Iggy has two hand-written bounded Rust model checkers for
  handovers and migrations, plus two boundary sweeps: every storage call of one 4-op partition
  WAL batch and every journal call of the migration supervisor `[test-only]`
  (`core/consensus/tests/handover_model/main.rs:18-24`,
  `core/upgrade/tests/decision_model/conformance.rs:37-123`).
- Pre-merge CI runs fixed simulator seeds, while nightly jobs explore rolling seed windows and
  file deduplicated bug issues on failure. Transfer nightly campaigns verify replay by running
  passing seeds twice, whereas geo campaigns run once by default `[test-only]`
  (`.github/workflows/simulator-transfer-nightly.yml:21-97`,
  `scripts/simulator-transfer-campaign.sh:35`).
- Wall-clock injection behind a dedicated clock trait reaches consensus alone, while shards read
  wall and monotonic time from their message bus. Production code in partitions, shards, and
  server cleaners still reads host clocks directly `[released]` (`core/clock/src/lib.rs:25-31`,
  `core/message_bus/src/lib.rs:820-842`).
- After the latest release, one Rust conformance runner and a plain-TCP fault proxy replaced
  per-language Gherkin suites across all nine SDKs. Tests live once in YAML, pass or fail
  centrally, and track remaining gaps in a checked skip list `[test-only]`
  (`core/conformance/src/main.rs:42-62`, `conformance/skips.toml:39-289`).
- Beyond simulation, Iggy runs real-process integration suites with loopback relays, an opt-in
  chaos suite, cross-revision upgrade harnesses, and Miri on unsafe protocol crates. No
  property-based crates, coverage-guided fuzzers, mutation tools, or concurrency checkers were
  found `[test-only]` (`core/integration/tests/cluster/chaos_monkey.rs:18-93`,
  `.github/actions/rust/pre-merge/action.yml:594-631`).
- After the latest release, workspace-wide Rust lints deny panics, unwraps, and unsafe code by
  default while permitting local unsafe opt-ins. Thirteen crates under `core/` carry local
  `#[expect(unsafe_code, ...)]` overrides `[master]` (`Cargo.toml:70-93`, `clippy.toml:20-22`).
- Rust coverage is collected in CI and uploaded to Codecov as an informational status only. No
  coverage floor blocks pull requests `[test-only]` (`codecov.yml:30-53`,
  `.github/workflows/_rust_tests.yml:62-95`).

## Terms

This table defines the Iggy and consensus terms used in the report.

| Term | Meaning in Apache Iggy |
| --- | --- |
| Shard | One single-threaded, core-local worker loop (`IggyShard`) owning a subset of partitions. |
| Viewstamped Replication (VSR) | The leader-based consensus protocol (`VsrConsensus`) replicating metadata and partition writes. |
| Primary and backup | The primary leads a group and orders writes; backups replicate and acknowledge them. |
| View and view change | A view is one leadership term; a view change elects a new primary and merges logs. |
| Quorum | The minimum replicas that must acknowledge a write or vote so committed writes survive failures. |
| Metadata and partition planes | Shard 0 runs one cluster metadata group; each partition runs its own consensus group. |
| Op, prepare, and commit | Each replicated command gets a sequence number (op), logs as a prepare, and commits at quorum. |
| Superblock | A persistent header recording a replica's view and identity so crashes never cause double votes. |
| State transfer | Copying snapshots, segments, or logs from a peer when a replica is missing history. |
| Incarnation and fencing | Recreating a topic assigns a new partition revision (incarnation); fencing rejects older ones. |
| Learner | A replica receiving replicated state during scaling without counting toward write quorums. |
| Conformance corpus, agent, and proxy | Shared YAML tests driven by one Rust runner against per-SDK child processes through a TCP fault proxy. |
| Lane and retained operation | A client write slot keeping one in-flight write at a time and retaining uncertain writes for replay. |

## Deterministic simulator architecture and seams

Iggy runs an entire multi-node cluster inside one single-threaded test process. Network I/O,
timers, clocks, disks, and object stores sit behind in-memory doubles, while each simulated
replica runs the production shard, consensus, metadata, and partition types, with a few
`simulator`-gated branches.

Each simulated node (`Replica`) runs production `IggyShard`, its message pump, `VsrConsensus`,
the metadata state machine (`MuxStateMachine`, mirrored across shards with `left-right`),
`IggyPartition`, and the partition and metadata recovery entry points `[test-only]`
(`core/simulator/src/replica.rs:80-89`). In `--shell` mode, simulated client requests also pass
through production `ServerHost` dispatch, the heartbeat verifier, and consumer-group liveness
loops (`core/simulator/src/replica.rs:277-338`, `core/simulator/src/lib.rs:1278-1280`).

Seven seams separate the simulated core from OS and cloud resources.

| Subsystem | Production side | Simulator double | Seam mechanism | Status |
| --- | --- | --- | --- | --- |
| Cluster and client bus | `IggyMessageBus` (`core/message_bus/src/lib.rs:911`) | `SharedSimOutbox` (`core/simulator/src/bus.rs:417`) | `MessageBus` and `ConnectionInstaller` traits | `[released]` seam, `[test-only]` double |
| Consensus wall clock | `IggySystemClock` (`core/clock/src/impls.rs:22-30`) | `SimClock` (`core/simulator/src/deps.rs:48-68`) | Type-erased `ConsensusClock` (`core/consensus/src/impls.rs:101`) | `[released]` seam, `[test-only]` double |
| Metadata WAL | On-disk `PrepareJournal` | `SimJournal<MemStorage>` (`core/simulator/src/deps.rs:135`) | Generic `Journal` parameter | `[released]` seam, `[test-only]` double |
| Superblock store | `PingPongSuperblock` | `SimSuperblock` (`core/simulator/src/deps.rs:883-979`) | Generic `SuperblockStore` parameter | `[released]` seam, `[test-only]` double |
| Partition WAL and disk | `WalStorage::Disk` (`core/journal/src/wal_storage.rs:34-39`) | `SimStorage` via `WalStorage::Injected` (`core/simulator/src/storage.rs:132`) | Enum variant, not feature-gated | `[released]` seam (moved from `core/partitions`), `[test-only]` double |
| Snapshots and read runtime | `SnapshotIo::Compio` and live timers | `SnapshotIo::Injected` (`core/metadata/src/impls/metadata/snapshot_io.rs:43-47`), `ReadRuntime` (`core/partitions/src/read_runtime.rs:43`) | `#[cfg(feature = "simulator")]` on `SnapshotIo::Injected`; plain `ReadRuntime` trait | `[master]` seams, `[test-only]` doubles |
| Tiered and geo bucket | S3, GCS, or local `ObjectStore` | `SimBucket` (`core/simulator/src/bucket.rs:89-100`) | `ObjectStore` trait | `[master]` seam, `[test-only]` double |

Async spawns and sleeps go through `MessageBus::spawn` and `MessageBus::sleep`. Inside the
simulator, `SharedSimOutbox` forwards them to the cooperative executor `DetExecutor` and virtual
timer wheel `TimerHandle` instead of `compio` (`core/simulator/src/bus.rs:382-405`,
`core/simulator/src/executor/mod.rs:105`, `core/simulator/src/executor/time.rs:48`).

Several crates define `simulator`, `test-fixtures`, or `fault-injection` Cargo features for test
hooks (`core/upgrade/src/cluster_control.rs:1374-1384`). Even though `core/server/Cargo.toml`
enables `metadata/simulator`, `partitions/test-fixtures`, and `shard/simulator` only in
`[dev-dependencies]`, Cargo workspace builds with `--bin iggy-server` unify `simulator` into the
server via `core/simulator` (`core/server/Cargo.toml:119-130`,
`core/partitions/Cargo.toml:39-42`). Manifest comments note that unification stays benign
because the server constructs only `WalStorage::Disk`, and `core/server_common` keeps OS-random
`hash_password` untouched alongside a separate `hash_with_fixed_salt` helper
(`core/server_common/src/crypto.rs:24-49`, `core/server_common/Cargo.toml:28-33`, `[released]`).
By contrast, `partitions/fault-injection` (which injects disk-full commit failures via
`IggyPartition::inject_commit_failure`) is requested only in `core/simulator`'s
`[dev-dependencies]`, so Cargo resolver v3 keeps it out of non-test builds
(`core/partitions/Cargo.toml:47-53`, `core/partitions/src/iggy_partition/commits.rs:165`,
`[test-only]`).

Whole-cluster simulation leaves four production areas uncovered:

- Network listeners, wire framing, TLS handshakes, and file-descriptor transfer for TCP, QUIC,
  HTTP, WebSocket, and IPC stay outside the simulator. Calling any file-descriptor transfer
  method on `SharedSimOutbox` panics (`core/simulator/src/bus.rs:515-584`).
- The HTTP API, external authentication and JWT checks, real S3 and GCS clients, and the Kafka
  gateway do not run in the simulator.
- Inside a simulated cluster (`Replica`), metadata consensus uses in-memory
  `SimJournal<MemStorage>` rather than production `PrepareJournal`
  (`core/simulator/src/deps.rs:133-135`). Production `PrepareJournal` runs over `SimStorage`
  only in single-component storage tests (`core/simulator/src/storage/tests/metadata_wal.rs:20`,
  `core/simulator/src/storage/tests/metadata_wal.rs:33-195`).
- Iggy's "Not modelled" list excludes seven areas: torn superblock writes (no physical slot
  framing), kernel direct I/O, device write caches, and actual filesystem crash guarantees, the
  initial buffered segment writer (`SegmentStorage::new` and `MessagesWriter::new`), packet bit
  corruption, multiple metadata consensus groups, production graceful shutdown and durable
  retirement, and kernel I/O scheduling, sockets, and wall clock time
  (`core/simulator/README.md:299-307`, `core/simulator/src/executor/mod.rs:245`,
  `core/simulator/src/deps.rs:883-979`).

## Determinism, seeding, replay, and shrinking

The simulator derives all randomness from one 64-bit seed, runs every future on one cooperative
thread, and hashes the schedule so that a second run of a seed can be compared.

`SimSeeds::derive` splits one root `u64` seed into seven independent `Xoshiro256PlusPlus`
streams for the network, workload, executor, entry shard selection, crash injector, swarm
profile, and storage faults `[test-only]` (`core/simulator/src/seeds.rs:40-82`). Comments pin
this field list as append-only so adding a new stream does not shift draws for existing seeds
(`core/simulator/src/seeds.rs:40-52`).

`DetExecutor` holds all simulated shard and background futures on one thread
(`core/simulator/src/executor/mod.rs:105`). Each poll chooses one ready task uniformly at random
and removes it while preserving relative order. If one step exceeds `POLL_BUDGET` (100,000
polls), the simulator panics to expose livelocks instead of hanging
(`core/simulator/src/lib.rs:122`). Virtual time moves only when `advance_time` is called, and
`TimerHandle` orders timers in a min-heap by deadline and sequence number so equal-deadline
timers fire FIFO (`core/simulator/src/executor/time.rs:48-95`).

`DetExecutor::schedule_hash` maintains a rolling FNV-1a hash over every task poll, spawn, and
timer fire to detect replay drift (`core/simulator/src/executor/mod.rs:359-378`,
`core/simulator/src/executor/mod.rs:541-554`). Two test layers check replay equality:

- Pre-merge tests run fixed seeds twice and assert identical stdout including the
  `executor schedule:` hash (`core/simulator/tests/lifecycle_seeds.rs:161-216`). They also
  verify that visiting sleeping partitions every tick (`--visit-every-partition`) keeps the same
  schedule hash as skipping sleepers, proving idle partitions do not alter live work
  (`core/simulator/README.md:222`).
- The shared campaign script defaults `REPLAY` to `0`, and the geo nightly campaign keeps
  `REPLAY=0` (`scripts/simulator-campaign.sh:34`, `scripts/simulator-geo-campaign.sh:47`). The
  transfer nightly campaign overrides this to `REPLAY=1`, running every passing seed twice and
  comparing summary and `executor schedule:` lines
  (`scripts/simulator-transfer-campaign.sh:35-37`, `scripts/simulator-campaign.sh:50-59`).

On panic, `workload-fuzz` prints `reproduce with --seed {seed}`
(`core/simulator/src/bin/workload-fuzz.rs:1233-1243`). Replay guarantees hold only under one
locked `Cargo.lock`, because updates to `rand` or `rand_xoshiro` can change draw sequences
(`core/simulator/src/executor/mod.rs:365-374`).

**Shrinking:** not found. Searching `core/simulator/` for `shrink`, `minimize`, and `delta`
found no trace minimizer; matches were comments at
`core/simulator/src/workload/ops/delete_partitions.rs:24` and
`core/simulator/src/stale_prepare_commit_tests.rs:456`, plus a `shrink_to_two` cluster-size
helper (`core/simulator/src/membership_recovery_tests.rs:669`). Failing seeds replay in full.

## Fault injection

The simulator injects faults across seven layers: packets, replica lifecycles, simulated disks,
metadata journals, superblocks, object storage, and clocks. Network, replica-lifecycle, restart
file-loss, bucket, and clock faults run in seeded workload campaigns, whereas operation-level
disk, journal, superblock, and keyed bucket hooks are used by targeted simulator tests.

### Network, process, and clock faults

`PacketSimulator` models point-to-point links with exponential latency (minimum one tick),
directed extra delay, delivery drops, and duplication `[test-only]`
(`core/simulator/src/packet.rs:109-227`, `core/simulator/src/packet.rs:581-1116`). Unless
ordered delivery is enabled, `ReadyQueue` reorders ready packets via reservoir sampling
(`core/simulator/src/ready_queue.rs:83-96`). When a link exceeds its queue bound (default 64
packets), random packets are evicted, forcing retransmission or log repair
(`core/simulator/src/packet.rs:109-125`). It also injects symmetric or asymmetric partitions,
clogging, per-command filters, and test drop hooks, without corrupting packet bits
(`core/simulator/README.md:304`). The `workload-fuzz` presets are `none`, `light`, `heavy`, and
`swarm` (which draws all network parameters from the seed)
(`core/simulator/src/bin/workload-fuzz.rs:497-531`, `core/simulator/src/packet.rs:193-227`).

`FaultInjector` and `Simulator` inject replica crashes, kills, restarts, pauses, and CPU
throttling (`core/simulator/src/workload/mod.rs:1849-2050`,
`core/simulator/src/lib.rs:1835-1983`). Hard crashes abort tasks immediately without graceful
drain (`core/simulator/src/executor/mod.rs:241-246`). Default stability windows keep a crashed
node down at least 300 ticks before restart and a restarted node up at least 500 ticks before
another crash (`core/simulator/src/workload/options.rs:36-41`,
`core/simulator/src/workload/options.rs:283-290`,
`core/simulator/src/workload/options.rs:331-332`, `core/simulator/src/workload/mod.rs:1926`,
`core/simulator/src/workload/mod.rs:1993`). `min_survivors` defaults to a strict majority
(`replica_count / 2 + 1`), which exceeds capped `quorum_replication` on some cluster sizes (for
four replicas, floor three vs commit quorum two) (`core/simulator/src/workload/options.rs:334`,
`core/consensus/src/impls.rs:229-240`). `spare_primary` defaults to `true` unless
`--crash-primary` is passed (`core/simulator/src/workload/options.rs:295-297`,
`core/simulator/src/workload/options.rs:333`). Restarts can wipe partition files, wipe metadata
files, or return a replica in a retiring state (`core/simulator/src/lib.rs:1835-1983`).

`TimerHandle::set_realtime_skew_micros` shifts wall-clock reads on `SimClock` and `SimOutbox`
without moving monotonic timers (`core/simulator/src/executor/time.rs:79-81`). Because replicas
in one `Simulator` share one `TimerHandle`, single-cluster runs model cluster-wide jumps only,
such as a 60-second backward NTP step across a restart (`core/simulator/src/lib.rs:709`,
`core/simulator/src/lib.rs:2143`, `core/simulator/src/restart_timestamp_floor_tests.rs:31`,
`core/simulator/src/restart_timestamp_floor_tests.rs:44`). In two-cluster `--geo --faults swarm`
runs, each cluster has its own `TimerHandle` and draws an independent skew of up to 120 seconds
ahead or behind on half of all seeds (`core/simulator/src/geo_fuzz.rs:165-168`,
`core/simulator/src/geo_fuzz.rs:191-193`).

### Storage, journal, superblock, and object-store faults

`SimStorage` separates dirty page-cache writes from synced durable state so tests can separate a
process crash from a power cut `[test-only]` (`core/simulator/src/storage.rs:44-129`,
`core/simulator/src/storage_faults.rs:36-85`). On `Crash::Process`, dirty writes stay visible
after restart; on `Crash::PowerLoss`, storage rolls back to synced state and unsynced writes
vanish. Seeded `workload-fuzz` campaigns do not invoke operation-level torn writes (`fail_at`,
`fail_next`, `cut_after`) or writeback errors; their storage loss is restart dropping partition
or metadata files (`core/simulator/src/workload/mod.rs:1938-1944`). Targeted simulator tests
exercise the finer storage hooks, several of which are gated behind `#[cfg(test)]`:

| Storage double | Injected faults | Citations |
| --- | --- | --- |
| `SimStorage` (partition files and snapshots) | Process kill vs power loss, before/after errors, torn and silent-torn writes, sector/block tears, `cut_after`; `#[cfg(test)]` pauses, unordered writeback, Linux `errseq` errors | `core/simulator/src/storage.rs:44-129`, `core/simulator/src/storage.rs:294-473` |
| `SimJournal` (cluster metadata WAL) | Process kill vs power loss cache discard; `#[cfg(test)]` held appends or syncs, delayed syncs, truncate failures, forgotten ops or bodies, manual writeback | `core/simulator/src/deps.rs:624-800` |
| `SimSuperblock` | `#[cfg(test)]` write failures, yielded writes, virtual-clock write delays (no torn superblock writes) | `core/simulator/src/deps.rs:883-979` |
| `SimBucket` (tiered and geo object store) | Uniform latency, transient errors, lost answers, stall, full outage, per-cluster link cut; `#[cfg(test)]` unreadable keys, held puts | `core/simulator/src/bucket.rs:66-77`, `core/simulator/src/bucket.rs:190-288`, `core/simulator/src/bucket.rs:1002-1024` |

Two faults directly test safety gates under failed or ambiguous I/O. When `SimSuperblock` fails
a write, `persist_superblock_if_needed` returns `false` and the shard withholds its view-scoped
send so a replica never sends in an unpersisted view (`core/simulator/src/deps.rs:888-891`).
When `SimBucket` triggers a lost answer, the object lands in the bucket while the caller sees an
error, forcing upload and replication paths to tolerate ambiguous writes
(`core/simulator/src/bucket.rs:73-76`).

## Oracles, invariants, and bounded model checkers

Iggy pairs per-step and quiescence simulator oracles with two boundary-fault sweeps, a
randomized consensus flow model, and two hand-written explicit-state Rust model checkers.

### Simulator oracles and vacuity checks

Every `Simulator::step` outbox drain calls `check_partition_ack`, which asserts that a
partition replica still requiring state transfer sends no `PrepareOk` in its current epoch and
view while skipping the metadata group, and `view_scoped_partition_frame`, which extracts
view-scoped partition frames so the harness records the highest view sent per replica and
incarnation `[test-only]` (`core/simulator/src/lib.rs:412-415`,
`core/simulator/src/lib.rs:1351-1359`, `core/simulator/src/frame_invariants.rs:38-52`,
`core/simulator/src/frame_invariants.rs:126-156`).

In non-geo workload runs, every tick runs `Invariants::check`
(`core/simulator/src/workload/mod.rs:1838`, `core/simulator/src/workload/oracle.rs:179`,
`core/simulator/src/workload/invariants.rs:129-191`). It asserts that commit offsets,
`(epoch, view)` pairs, and the metadata change-log head never regress, that no applied log
contradiction occurs, that each client keeps at most one in-flight request, and that zero frames
drop as unroutable. It also catches liveness wedges: a recovery barrier or commit-prefix hole
wedged for 2,000 ticks, or a state transfer wedged for 50,000 ticks with a reachable donor,
fails the run. Alongside it, `StateChecker` verifies checksum-to-offset equivalence, parent
checksum links, absence of header gaps above snapshot or eviction floors, and consumer-group
owner fencing (`core/simulator/src/workload/state_checker.rs:145-429`). `PollReadback` checks on
every served poll that offsets are contiguous, repeatable, and backed by a live committed prefix
(`core/simulator/src/workload/readback.rs:213-336`).

At quiescence, `assert_converged` verifies that live replicas agree on committed metadata and
partition prefixes, that every live namespace has one primary and matching incarnations, and
that no live replica is ahead of the primary (`core/simulator/src/workload/oracle.rs:665`,
`core/simulator/src/workload/oracle.rs:679-790`). It also checks that committed sends, served
polls, consumer-group owners, retirements, offsets, and change logs agree across replicas.

`Shadow` and `ServerAuditor` predict entity-level replies by name
(`core/simulator/src/workload/shadow.rs:18-27`, `core/simulator/src/workload/auditor.rs:108-164`).
Strict reply matching runs only in serial runs with one client and one in-flight request
(`core/simulator/src/workload/mod.rs:218-219`). Concurrent runs check agreement, readback, and
invariants rather than linearizability: no Porcupine-, Jepsen-, or Elle-style history checker
was found (searched `core/simulator/` and `core/integration/` for `lineariz`, `porcupine`, and
`history_check`). To reject vacuous runs, `workload-fuzz` exits with `EXIT_VACUOUS` (code `3`,
distinct from invalid config `2` and panic `101`) if configured commit, fault, transfer, poll,
or lifecycle floors are unmet (`core/simulator/src/bin/workload-fuzz.rs:89`,
`core/simulator/src/bin/workload-fuzz.rs:1158-1228`,
`core/simulator/tests/lifecycle_seeds.rs:308-316`).

Two-cluster `--geo` runs dispatch to `run_geo` and skip `Invariants::check`, `StateChecker`, and
`assert_converged` (`core/simulator/src/bin/workload-fuzz.rs:1080-1081`). Instead, they check
six geo properties: every acknowledged send is read once in order (`G1`), the shadow serves a
prefix of the origin (`G2`), no replica writes to a foreign bucket (`G3`), shadow commit offsets
never decrease (`G5`), the shadow converges after healing (`G6`), and every acknowledged send
reaches the origin bucket (`G8`) (`core/simulator/src/geo_fuzz.rs:27-39`).

### Boundary-fault sweeps, randomized flow model, and explicit-state model checkers

No external formal models (TLA+, Quint, Alloy, or P) and no Rust formal-verification tools
(Stateright, Kani, or Verus) were found anywhere in the repository (searched the whole tree for
`.tla`, `.qnt`, `.als`, `.p`, `stateright`, `tlaplus`, `quint`, `alloy`, `kani`, and `verus`).
Instead, Iggy uses three custom Rust verification harnesses `[test-only]`:

- **Fault-at-every-boundary sweeps:** Two deterministic sweeps inject faults at every call
  boundary: one fails every storage call of a single 4-op partition WAL batch, and the other
  fails every journal call of the migration supervisor. The storage sweep records a clean 4-op
  batch trace and replays it failing every trace index with `Before`, `After`, and `TornWrite`
  followed by `Crash::PowerLoss`, asserting recovery never exposes a partial batch (head `0` or
  `4`, always `4` once acknowledged) (`core/simulator/src/storage/tests/checkpoints.rs:281-308`).
  The migration sweep kills the supervisor at every migration journal call (over 30 deaths per
  run) for grant and abort winners, asserting no side effect follows a failed write and one
  winner settles (`core/simulator/src/upgrade_schedule/transfer.rs:197-208`,
  `core/simulator/src/upgrade_schedule/transfer.rs:1412-1439`).
- **Seeded randomized replication flow model:** Already present in `server-0.10.0`, a consensus
  unit test runs 16 seeds of 20,000 steps with drops, failures, and busy replies
  (`core/consensus/src/replication.rs:1950-1988`). It checks credit bounds each step, asserts
  nonzero refusals and replays against vacuity, and verifies full catch-up once faults stop.
- **Bounded explicit-state BFS/DFS model checkers:** Added after `server-0.10.0`,
  `handover_model` explores consensus group handovers across replica sets, checking history
  survival, absence of dead ends, and 11 `Situation` milestones against production quorum
  functions (`quorum_replication`, `quorum_view_change`, `quorum_nack_prepare`), with
  single-guard negative controls and `#![cfg(not(miri))]`
  (`core/consensus/tests/handover_model/main.rs:18-95`,
  `core/consensus/tests/handover_model/explore.rs:38-200`). `decision_model` explores
  cross-cluster migration authority over a million-plus states (compiled at `opt-level = 3` in
  dev via `Cargo.toml:413-415`) with negative controls for all 21 `Guard` variants, and replays
  finishing traces against production `upgrade::migrate`
  (`core/upgrade/tests/decision_model/main.rs:243-320`,
  `core/upgrade/tests/decision_model/conformance.rs:37-123`).

## Simulator scheduling and failing seeds

Iggy runs fixed simulator seeds on pull requests and larger rolling seed campaigns on nightly
schedules `[test-only]`. None of the nightly workflows existed at `server-0.10.0`.

| Schedule | Target | Budget and profile | Failure handling |
| --- | --- | --- | --- |
| Pre-merge PRs | `core/simulator/tests/lifecycle_seeds.rs:118-306` via `cargo nextest` | Fixed seeds (lifecycle, consumer, transfer, replay/sleeper comparisons, CLI and vacuity checks) | Fails PR gate; panic hook prints `--seed` command (`core/simulator/src/bin/workload-fuzz.rs:1233-1243`) |
| Nightly `03:47 UTC` | `.github/workflows/simulator-transfer-nightly.yml:21-97` | 256 rolling seeds per plane (`partition`, `metadata`), `REPLAY=1`, `[profile.fuzz]` (`scripts/simulator-transfer-campaign.sh:35-36`) | 30-day artifact; separate `report` job files or updates a `bug` issue |
| Nightly `03:17 UTC` | `.github/workflows/simulator-geo-nightly.yml:29-96` | 2,000 rolling geo seeds (`--geo --faults swarm`), `REPLAY=0` (`scripts/simulator-geo-campaign.sh:43-54`) | Artifact on failure; separate `report` job files or updates a `bug` issue |
| Nightly `03:37 UTC` | `.github/workflows/handover-model-nightly.yml:25-96` | 4 matrix slices of `handover_model`, 90-minute timeout | Separate `report` job files or updates a `bug` issue |

`[profile.fuzz]` enables release optimizations while keeping `debug-assertions = true` and
`overflow-checks = true` so invariant checks remain active (`Cargo.toml:392-397`). Each nightly
workflow splits test execution from issue filing so test jobs hold no `issues: write` permission
(`.github/workflows/miri-nightly.yml:46-58`).

## Clock abstraction and direct wall-clock reads

Iggy uses two time seams rather than one universal clock: one wall-clock trait for consensus
and one set of bus methods for shards. Outside those seams, production code reads host clocks
directly in many modules.

`core/clock` `[released]` defines a single-method `Clock` trait returning `Realtime`, with
`IggySystemClock` delegating to `IggyTimestamp::now()` (`core/clock/src/lib.rs:25-34`,
`core/clock/src/impls.rs:22-30`). Only three crates depend on `core/clock`: `core/consensus`,
`core/simulator`, and `core/metadata` in `[dev-dependencies]` (`core/consensus/Cargo.toml:36`,
`core/simulator/Cargo.toml:29`, `core/metadata/Cargo.toml:67`). Inside `core/consensus`,
`ConsensusClock` type-erases `Rc<dyn Clock<Realtime = IggyTimestamp>>`
(`core/consensus/src/impls.rs:96-119`, `[released]`). Server boot passes
`ConsensusClock::system()` via `PartitionConsensusConfig::new`
(`core/server/src/boot/recovery.rs:196-200`, `core/shard/src/lib.rs:357-359`, `[released]`) and
the restore constructors: `VsrConsensus::restored` `[released]` plus `restored_voter` and
`restored_learner` `[master]` (`core/server/src/boot/recovery.rs:1300-1325`,
`core/consensus/src/impls/construction.rs:500-605`).

`MessageBus` `[released]` provides the second seam via `realtime_micros`, `monotonic_now`, and
`monotonic_micros`, defaulting to `IggyTimestamp::now()`, `Instant::now()`, and elapsed
microseconds from a process-wide `OnceLock<Instant>` (`core/message_bus/src/lib.rs:692-695`,
`core/message_bus/src/lib.rs:820-842`, `core/message_bus/src/lib.rs:2035-2053`). Comments note
that non-zero shards (such as login token-expiry checks) read bus time because `VsrConsensus`'s
metadata clock lives only on shard 0 (`core/message_bus/src/lib.rs:823-833`).

Production code outside both seams still calls host clocks directly:

- `IggyTimestamp::now()` (`SystemTime::now()` at `core/common/src/utils/timestamp.rs:228`) runs
  directly in partition construction and tiered uploads
  (`core/partitions/src/iggy_partition/construction.rs:129`,
  `core/partitions/src/iggy_partition/uploads.rs:191`,
  `core/partitions/src/iggy_partition/uploads.rs:843`), geo-link lag reporting
  (`core/shard/src/link_pulls/task.rs:1623`), HTTP JWT issuance
  (`core/server/src/http/jwt.rs:211`), partition reconciliation and cleaners
  (`core/server/src/partition_helpers.rs:2223`, `core/server/src/partition_reconciler.rs:980`,
  `core/server/src/personal_access_token_cleaner.rs:90`,
  `core/server/src/segment_cleaner.rs:102`), store identity checks
  (`core/server/src/store_identity.rs:489`), and fatal markers
  (`core/server_common/src/fatal.rs:150`).
- `SystemTime::now()` runs directly in credential refresh
  (`core/server/src/credential_refresh.rs:261`,
  `core/object_store/src/gcs/credentials/mod.rs:217`), migration timestamps `[master]`
  (`core/upgrade/src/migrate/control.rs:1265`), and log rotation
  (`core/server_common/src/log/logger.rs:763`).
- `Instant::now()` runs directly for deadlines and throttling outside `MessageBus` in partition
  reads and persistence (`core/partitions/src/read_runtime.rs:88`,
  `core/partitions/src/persistence.rs:1529`), geo pulls and writeback
  (`core/shard/src/link_pulls/task.rs:466`, `core/server_common/src/write_back.rs:87-107`),
  connection caps and installers (`core/message_bus/src/connection_cap.rs:87`,
  `core/message_bus/src/installer/common.rs:47-50`), credential boot
  (`core/server/src/boot/credentials.rs:128`), and migration control `[master]`
  (`core/upgrade/src/migrate/control.rs:1405-1406`).

## Cross-SDK conformance suite (RFC 3)

After `server-0.10.0`, Iggy replaced its per-SDK Gherkin suites (where each new step phrase
needed nine implementations; `rfcs/rfc-3-sdk-conformance.md:75-81`) with one YAML test corpus
judged by one Rust orchestrator. Each SDK maintains a thin adapter process that turns JSON
commands into SDK calls, while the orchestrator checks replies and wire-level fault handling
centrally.

In `server-0.10.0`, cross-SDK tests lived under `bdd/` (9 feature files); RFC 3 (`#4915`)
records 22,903 lines of per-SDK step code on 2026-11-05 (`rfcs/rfc-3-sdk-conformance.md:77-79`).
Its replacement, `iggy-conformance` `[test-only]`, loads strict-schema YAML
(`schema_version: "1.0"`, rejecting unknown keys), sets up `initial_data` and checks `outcome`
via its Rust SDK admin client, and drives each SDK agent over stdin/stdout JSON lines
(`core/conformance/src/main.rs:42-119`, `core/conformance/src/protocol.rs:32-161`,
`conformance/README.md:97-291`). Because agents never decide pass or fail, one matcher enforces
identical semantics across Rust, Go, Python, C#, Java, Swift, Node.js, C++, and PHP
(`rfcs/rfc-3-sdk-conformance.md:9-13`).

RFC 3 notes that the server has no failpoints and a proxy needs no server changes
(`rfcs/rfc-3-sdk-conformance.md:1037-1041`); `iggy-conformance` embeds a plain-TCP fault proxy
(`core/conformance/src/proxy.rs:18-197`). It parses the 256-byte VSR header and reply result
section while forwarding bytes intact so checksums stay valid, records frames for
`expect_frames`, and can drop requests or replies, close connections, delay frames, or refuse
connections. When the proxy drops a replicated send reply, the client cannot tell whether the
write committed: it must return `operation_uncertain` (error `14006`), block later writes on
that lane locally with `lane_blocked` (`14007`) without wire traffic, and replay the original
request number on `resolve_operation` so the server stores the batch once
(`rfcs/rfc-3-sdk-conformance.md:57-62`). For two-node clusters, `--cluster-proxy-host`
(`127.0.1.1`) uses CIDR-scoped advertised addresses so clients remain behind the proxy after
leader redirects while the admin client connects directly
(`scripts/run-conformance-tests.sh:212-223`, `conformance/README.md:237-244`).

The conformance script boots four disposable `iggy-server` processes (single node, no-quorum
node, and two-node cluster) and runs the chosen SDK agent
(`scripts/run-conformance-tests.sh:256-342`). In CI, the Go agent builds with `-race` and
`GORACE=halt_on_error=1`, and affected SDK jobs publish one Markdown matrix table
(`.github/actions/conformance/pre-merge/action.yml:117-118`,
`.github/workflows/_test_conformance.yml:32-80`).

Known SDK gaps live in `conformance/skips.toml` and are checked by `SkipList`
(`core/conformance/src/skips.rs:44-83`, `core/conformance/src/skips.rs:243-388`). Each
`[[skip]]` or `[[divergence]]` entry requires an `apache/iggy` issue URL, a reason, and the
missing capability or failing stage. Unlisted skips or failures fail the run, stale test IDs
fail unfiltered runs, and listed tests that start passing also fail the run so stale entries
must be removed. The module comment calls the list one that "can only shrink"
(`core/conformance/src/skips.rs:25-26`), though nothing in `skips.rs` diffs against a base
branch to block new entries.

All four RFC 3 phases have landed, and `bdd/` was deleted in commit `160499753` (`#5336`)
(`rfcs/rfc-3-sdk-conformance.md:963-973`). As counted across `conformance/tests/`, the corpus
holds 24 YAML files and 131 tests across nine SDKs. `conformance/skips.toml:39-289` has 36
`[[skip]]` entries (32 PHP `#3302`, 4 Python `#3893`, several repeating the same missing call
or paging-only limit) and 0 `[[divergence]]` entries.
Weekly agent mutation, differential mode, non-TCP proxy faults, and server failpoints remain
unbuilt `[documented]` (`rfcs/rfc-3-sdk-conformance.md:922-928`,
`rfcs/rfc-3-sdk-conformance.md:1162-1166`).

## Integration, upgrade, Miri, and absent test classes

In-process simulation does not exercise real sockets, process boundaries, on-disk format changes
across releases, or Rust undefined behaviour in unsafe buffers. Iggy tests those areas with
subprocess integration suites, live-cluster chaos tests, cross-version upgrade harnesses, and
Miri. Property-based testing, coverage-guided fuzzing, mutation testing, and concurrency model
checkers were not found.

### Integration harness and live-cluster chaos

User documentation states that `iggy-server` ships as a standalone binary with no embedded test
server (`docs/server/testing.mdx:6`). In the repository, `TestHarness` and `#[iggy_harness]`
spawn real `iggy-server` subprocesses with temporary directories, reserved ports, and generated
transport matrices `[test-only]` (`core/harness_derive/src/lib.rs:61-94`,
`core/integration/src/harness/mod.rs:43-89`). Two loopback TCP relays inject live network faults
without root privileges: `PeerRelays` isolates nodes and counts replica frames
(`core/integration/src/harness/peer_relay.rs:107-335`), and `LinkRelay` cuts or delays geo links
(`core/integration/src/harness/link_relay.rs:54-180`). Disk helpers compare replica segments,
consumer offsets, and superblocks (`core/integration/src/harness/disk.rs:472-505`,
`core/integration/src/harness/disk.rs:705-715`, `core/integration/src/harness/disk.rs:822-850`).

An opt-in (`#[ignore]`) chaos suite drives 3- to 5-node clusters through 13 fault plans at the
pin (kills, stops, `SIGSTOP` pauses, isolation, cascading crashes, full outages, and membership
moves) and compares segment files byte for byte after `SIGTERM`; the `server-0.10.0` release has
12 plans, and `membership-move` was added after it `[test-only]`
(`core/integration/tests/cluster/chaos_monkey.rs:18-180`). Its header marks five scenarios
(`rolling-restart`, `pause`, `isolate`, `cascading-crash`, `full-outage`) as failing on `master`
due to producer stalls, evicted sessions staying `unauthenticated`, or partition fencing; two
more (`rolling-crash` `#4438`, `split-primaries` `#4436`) describe defects with
`"Expected: pass"` without stating current `master` status
(`core/integration/tests/cluster/chaos_monkey.rs:84-93`,
`core/integration/tests/cluster/chaos_monkey.rs:156-180`). Under `replicated` durability, a
`full-outage` or `cascading-crash` can lose acknowledged writes not yet handed to the OS
(`core/integration/tests/cluster/chaos_monkey.rs:88-89`).

### Upgrade and storage compatibility

Iggy tests upgrades in three harnesses `[test-only]`:

- **On-disk roll-forward:** Present in `server-0.10.0`, this script builds a baseline server
  from the PR merge parent, seeds a data directory with a JSON record, and boots HEAD's server
  against a copy (`--retries 0`, `--no-tests=fail`) (`scripts/ci/storage-compat.sh:24-64`,
  `scripts/ci/storage-compat.sh:210-248`). Three `breaking:*` PR labels bypass the gate
  (`.github/workflows/_rust.yml:66-93`).
- **Cross-revision scaling and rolling compatibility:** Added after `server-0.10.0`, this script
  builds selected historical revisions (`revision_8` through `revision_28`, plus
  `server-0.10.1-edge.9` through `edge.16`) for stopped-disk and protocol restarts
  (`scripts/ci/scaling-compat.sh:23-69`, `scripts/ci/scaling-compat.sh:70-182`). It also
  synthesizes a `1.2.0` / `1.2.1` rolling-upgrade pair against `RELEASE_COMPATIBILITY` and
  `PUBLISHED`, both empty `&[]` at the pin `[master]` (`scripts/ci/scaling-compat.sh:203-222`,
  `core/server/src/release_compatibility.rs:27`, `core/server/src/release_compatibility.rs:120`).
- **Simulated rolling upgrades and migrations:** Added after `server-0.10.0`,
  `upgrade_schedule.rs` and seven files under `upgrade_schedule/` (8,564 lines, 66 tests: 51
  `#[test]` and 15 `#[tokio::test]`) simulate rolling restarts across all voter permutations,
  log trimming, evidence checks, and cross-cluster migrations with faults
  (`core/simulator/src/upgrade_schedule.rs:132-196`,
  `core/simulator/src/upgrade_schedule/transfer.rs:95-208`,
  `core/simulator/src/upgrade_schedule/trim.rs:35-58`).

### Miri and absent test classes

Pre-merge CI runs Miri on `nightly-2026-11-12` with tree borrows and strict provenance across
`iggy_binary_protocol`, `consensus`, and three unsafe `server_common` modules (`iobuf`,
`consensus_message`, `buffer::miri_tests`), plus doctests for `iggy_binary_protocol` and
`consensus` `[test-only]` (`.github/actions/rust/pre-merge/action.yml:585-631`). Nextest
excludes 13 modules and one randomized replication test of `consensus`, plus 2 large
`iggy_binary_protocol` tests, as too slow for PRs (`.config/nextest.toml:144-175`). Added after
`server-0.10.0`, the nightly Miri job (`02:37 UTC`, 150-minute timeout) runs that excluded
complement on `iggy_binary_protocol` and `consensus` only; `server_common`'s three modules run
pre-merge only (`.github/workflows/miri-nightly.yml:24-93`,
`.github/actions/rust/pre-merge/action.yml:608-617`). Crates invoking `compio` (`journal`,
`metadata`, `partitions`, `common`) cannot run under Miri because Miri does not emulate
`io_uring` syscalls (`.github/config/components.yml:112-119`).

**Absent test classes (not found):** Searching `core/`, `gateways/`, and `foreign/` (excluding
lockfiles) found no property-based crates (`proptest`, `quickcheck`, `bolero`, `arbtest`,
`hypothesis`, `fast-check`, `jqwik`, `fscheck`, `gopter`, `rapid`), no coverage-guided fuzzers
(`cargo-fuzz`, `libFuzzer`, `afl`, `honggfuzz`, `fuzz_target`, `go test -fuzz`), no mutation
testing (`cargo-mutants`), and no concurrency checkers (`loom`, `shuttle`). `Cargo.lock` lists
`arbitrary`, `libfuzzer-sys`, and `loom` solely as transitive dependencies of upstream crates.

## CI gates, lints, unsafe-code policy, coverage, and supply chain

Iggy routes pull-request checks by changed components and shards Rust test suites. Alongside
routing, CI enforces one workspace-wide lint policy, reports code coverage, and checks licences
and supply-chain advisories.

Pre-merge routing uses `.github/config/components.yml:18-699` and `cargo-rail` to select
affected packages and shard `cargo nextest` across four partitions under `--profile ci`
(`retries = 3`, except Kafka failover tests at `retries = 0`) `[test-only]`
(`.github/workflows/pre-merge.yml:61-260`, `.github/workflows/_rust_tests.yml:37-108`,
`.github/actions/rust/pre-merge/action.yml:139-146`, `.config/nextest.toml:177-185`).

- **Lints and `unsafe_code` policy `[master]`:** At `server-0.10.0`, `[workspace.lints.rust]`
  set only `warnings = "deny"`. After the tag, `[workspace.lints]` added `clippy::all`,
  `clippy::pedantic`, panics, unwraps, todos, missing docs, wildcard enum arms, unused results,
  unreasoned `allow` attributes, and `unsafe_code` as `"deny"`, with `clippy::nursery = "warn"`
  (`Cargo.toml:70-93`). All 38 workspace members inherit workspace lints, and CI checks that the
  three excluded Rust bindings (`foreign/cpp`, `foreign/php`, `foreign/python`) match verbatim
  (`.github/workflows/_common.yml:276-286`). `clippy.toml` (absent at `server-0.10.0`)
  re-enables `unwrap_used`, `expect_used`, and `panic` in tests (`clippy.toml:20-22`). Because
  `unsafe_code` is `"deny"` rather than `"forbid"`, modules opt in locally with
  `#[expect(unsafe_code, reason = "...")]`; 13 crates under `core/` carry `unsafe_code`
  attributes.
- **Coverage `[test-only]`:** Rust test shards upload `cargo-llvm-cov` JSON with
  `continue-on-error: true`, and a baseline job refreshes `master` across 8 languages
  (`.github/workflows/_rust_tests.yml:62-95`, `.github/workflows/coverage-baseline.yml:18-40`).
  Both project (`target: auto`, `threshold: 1%`) and patch (`target: 50%`, `threshold: 5%`)
  Codecov statuses are `informational: true`, so no floor blocks merges (`codecov.yml:30-53`).
- **Dependencies, licences, and hygiene `[test-only]`:** Added after `server-0.10.0`,
  `cargo-deny` blocks PRs on 17 allowed SPDX licences, bans (`multiple-versions = "warn"`), and
  unknown registries or git sources (`deny.toml:18-78`, `scripts/ci/cargo-deny.sh:40-47`).
  RustSec `advisories` (`unmaintained = "workspace"`, 10 dated ignores through `2027-02-27`) run
  non-blocking on PRs and nightly (`.github/actions/rust/pre-merge/action.yml:236-249`,
  `.github/workflows/cargo-deny-advisories.yml:20-140`). `cargo-about` and HawkEye check licence
  attribution and Apache-2.0 headers (`about.toml:55-92`,
  `.github/workflows/_common.yml:137-168`). Pre-merge jobs also enforce formatting, Linux/macOS
  Clippy, unused dependencies, rustdoc, MSRV `1.95` on 5 published crates, a `ring` ban on
  `iggy` and `server`, a 2,500 code-line cap on `.rs` files, and repository hygiene checks
  (`.github/actions/rust/pre-merge/action.yml:162-265`, `scripts/ci/file-length.sh:37-42`,
  `.github/workflows/_common.yml:125-317`).

## Recorded bugs found by the simulator and conformance suite

Iggy's commit history and RFC 3 record concrete consensus, simulator, and cross-SDK bugs
discovered or reproduced by these tools. Several simulator failures are pinned as regression
tests.

- **Simulator seed `211` view-change stall (`#4109`, commit `73a0bed8b`):** With a dead replica,
  a survivor holding a prepare header without its body counted as neither a copy nor a nack,
  leaving `merge_dvc_quorum` stuck while clients retried. Fixed in `tally_op` and pinned as a
  regression test (`core/simulator/src/tests/shell_workloads.rs:563-615`).
- **Simulator lifecycle seed `178` restart fence (`#4875`, commit `1a39354e3`):** A restarted
  replica hit a fatal `SendMessages` commit because simulated WAL attachment left
  `recovered_unproven` false, skipping the recovered-history fence; pinned in pre-merge seeds
  (`core/simulator/tests/lifecycle_seeds.rs:130`).
- **Post-fix view-change cluster verification (`#5482`, commit `fda0f56f4`):** Added cluster
  scenarios after unit-tested fixes existed for 17 view-change defects and verified that
  reverting 3 of those fixes failed the new scenarios, rather than reporting simulator discovery
  (`core/simulator/src/view_change_data_loss_tests.rs:43-56`).
- **RFC 3 conformance cross-SDK bugs:** The 55-test prototype uncovered 39 cross-SDK divergences
  (`rfcs/rfc-3-sdk-conformance.md:22-48`, `rfcs/rfc-3-sdk-conformance.md:937-949`), and the
  corpus drove fixes across seven foreign SDKs:
  - **Swift (`#5177`, `#5231`, `c778be685`, `b445606be`):** wrong uncertain-write error code,
    random IDs instead of wire request numbers, and unmultiplexed deferred polls.
  - **Go (`#5334`, `#5431`, `5457335f2`, `2c47c83a0`):** error codes instead of `nil` for
    missing entities, wrong missing-group error, and empty-reply panic in `GetClient`.
  - **Java (`#5170`, `#5432`, `b733e35a6`, `2ce76acae`):** root `userId` `0` treated as
    unauthenticated, `IndexOutOfBoundsException` on missing clients, and zero origin timestamps.
  - **Node.js (`#5188`, `#5433`, `63351dc59`, `3b10d8dad`):** dropped topics and consumer groups,
    unsigned sentinel for anonymous clients, and missing permission-clear path.
  - **C++ (`#5201`, `#5434`, `25e49dd84`, `211d8b98d`):** dropped `IggyError` codes on 22 calls,
    exceptions instead of `std::nullopt` for missing resources, and missing token login.
  - **C# (`#5165`, `#5439`, `67e27cf22`, `c2e0051c9`):** missing `DisconnectAsync`, wrong
    missing-group error, and zero origin timestamps (`c2e0051c9` cites "A differential run of
    the conformance corpus against the Rust SDK", though no differential mode exists at the
    pin).
  - **PHP (`#5224`, `27d711ebc`):** omitted return values, message headers, origin timestamps,
    and metadata fields.
  - For Python, commit `1d75c695d` (`#5158`) fixed numeric IDs in `consumer_group` and removed a
    `conformance/skips.toml` entry without stating that the suite discovered the bug.

No commit message attributed a bug's initial discovery to Miri, `handover_model`, or
`decision_model` (searched git log for `miri`, `handover_model`, `decision_model`, `found by`,
and `caught by`).

## How this differs from pachinko today

This table compares Iggy's correctness and testing approach at the pin with pachinko's current
single-node, in-memory design.

| Topic | Apache Iggy | pachinko |
| --- | --- | --- |
| Behavioural specification | No separate specification language found (searched `.allium`, `.tla`, `.qnt`, `.als`, `.p`); RFC 3 notes Rust SDK types define canonical conformance forms (`rfcs/rfc-3-sdk-conformance.md:981`). | Allium specification (`pachinko:docs/specs/pachinko.allium:1-15`), gated by `bg-run-allium check` and `analyse` (`pachinko:docs/reference/quality-gates.md:35-36`). |
| Formal and explicit-state models | Two hand-written Rust BFS/DFS checkers (`core/consensus/tests/handover_model/main.rs:18-24`, `core/upgrade/tests/decision_model/main.rs:243-320`) with single-guard negative controls. | Quint model checked with Apalache across 22 pass shards, 1 witness part, and 4 mutant shards: 27 CI legs, 11 rules, 51 properties, 11 witnesses, 42 mutants (`pachinko:quint/verify.txt:16-61`, `pachinko:docs/decisions/0022-quint-model-of-the-queue.md:686-689`, `pachinko:.github/workflows/ci.yml:304-332`). |
| Effect boundary | Generic traits (`MessageBus`, `Journal`, `SuperblockStore`), `WalStorage::Injected`, and `simulator` hooks; direct host clock calls remain in server and partition code (`core/partitions/src/iggy_partition/uploads.rs:191`). | `libpachinko` performs no effects; an effects check bans 8 effect crates and std effect APIs via Clippy with a positive-control fixture (`pachinko:docs/reference/quality-gates.md:26`, `pachinko:docs/reference/quality-gates.md:122-160`). |
| Clock model | Wall-clock `Clock::realtime` (`core/clock/src/lib.rs:25-31`) type-erased in `ConsensusClock`, plus separate `MessageBus` realtime and monotonic methods (`core/message_bus/src/lib.rs:692-842`). | `libpachinko::clock::Clock::now` (`pachinko:crates/libpachinko/src/clock.rs:28-37`); queue holds `now = max(reading, latest)`, and `pachinko::SystemClock` is anchored monotonic (`pachinko:crates/pachinko/src/clock.rs:11-47`, `pachinko:docs/decisions/0026-clock-model.md:11-60`). |
| Simulation and shrinking | Multi-replica discrete-event simulator (`DetExecutor`, `PacketSimulator`, `SimStorage`, `workload-fuzz`) with per-step invariants, vacuity floors, and nightly seeds; no shrinker (`core/simulator/src/executor/mod.rs:105`). | 512 seeded `proptest` walks (1 to 80 steps) over `Queue` against an in-test model checking 48 invariants and reachability with automatic shrinking (`pachinko:docs/reference/testing.md:56-60`, `pachinko:docs/reference/testing.md:129-147`); no multi-node or disk simulator. |
| Reference double and SDK conformance | 9-SDK YAML conformance corpus judged by `iggy-conformance` and a plain-TCP fault proxy (`core/conformance/src/main.rs:42-62`, `core/conformance/src/skips.rs:243-328`). | Standalone Python specification double (`pachinko:double/README.md:1-30`) checking 115 scenarios and 48 invariants outside `just check` and CI; separate `pachinko_client` repo not covered here. |
| Fuzz, mutation, and Miri | Miri pre-merge on `iggy_binary_protocol`, `consensus`, and three `server_common` modules, and nightly on `iggy_binary_protocol` and `consensus` only (`.github/actions/rust/pre-merge/action.yml:608-617`); no `cargo-fuzz`, `proptest`, or `cargo-mutants`. | Placeholder `fuzz/` smoke target (`pachinko:fuzz/fuzz_targets/smoke.rs:1-16`) and `just mutants` (`pachinko:Justfile:494-495`), both weekly non-blocking reports (`pachinko:.github/workflows/fuzz.yml:3-6`, `pachinko:.github/workflows/mutants.yml:3-11`); no Miri. |
| `unsafe_code` and lints | `unsafe_code = "deny"` (`Cargo.toml:90`), locally overridden via `#[expect(unsafe_code, ...)]` in 13 `core/` crates; `clippy::pedantic = "deny"`. | `unsafe_code = "forbid"` (`pachinko:Cargo.toml:80-82`), unoverridable; `clippy::pedantic = "warn"` turned fatal by `just clippy`'s `-D warnings` (`pachinko:Justfile:417-420`). |
| Coverage gate | `cargo-llvm-cov` uploaded to Codecov with `continue-on-error: true` and `informational: true` (`codecov.yml:30-53`, `.github/workflows/_rust_tests.yml:62-95`); no blocking floor. | `cargo llvm-cov report --fail-under-lines 90` blocks `just check` (`pachinko:Justfile:33`, `pachinko:Justfile:461`, `pachinko:docs/reference/quality-gates.md:29`). |
| Dependency and licence checks | `cargo-deny` blocks on licences, bans, and sources; `advisories` are non-blocking on PRs and nightly (`scripts/ci/cargo-deny.sh:40-47`, `deny.toml:18-78`); `cargo-about` and HawkEye. | Offline `cargo deny check licenses bans sources` in `just check` (`exclude-dev = true`, bans `openssl-sys`, `pachinko:deny.toml:1-68`); `advisories` (`yanked = "deny"`) run via `just audit` (`pachinko:deny.toml:14-19`). |

## Limits Iggy records itself

These gaps, TODOs, and non-guarantees are explicitly recorded in Iggy's code, RFCs, or configs.

- Simulated clusters use `SimJournal<MemStorage>` with a TODO to replace it with the real
  metadata `Journal`, and `SimJournal::entry` ignores the caller's checksum
  (`core/simulator/src/deps.rs:133`, `core/simulator/src/deps.rs:437-439`).
- `PacketSimulator` has a TODO to implement `record` and `replay_recorded` for deterministic
  packet-trace replay (`core/simulator/src/packet.rs:783`).
- The fuzzer cannot compare reclaimed bytes or incarnations with no live hosts
  (`core/simulator/README.md:216`).
- Seven behaviours are unmodelled in the simulator: torn superblock writes, kernel direct I/O,
  device write caches, and actual filesystem crash guarantees, the initial buffered segment
  writer (`SegmentStorage::new`, `MessagesWriter::new`), packet corruption, multiple metadata
  consensus groups, production shutdown and durable retirement, and kernel I/O scheduling,
  sockets, and wall clock time (`core/simulator/README.md:299-307`).
- Seeded `workload-fuzz` campaigns inject restart file loss rather than operation-level torn
  writes or writeback errors, while `SimStorage` writeback and pause hooks, `SimJournal` fault
  hooks, `SimSuperblock` write faults, and `SimBucket` unreadable-key and held-put hooks are
  `#[cfg(test)]` only (`core/simulator/src/workload/mod.rs:1938-1944`,
  `core/simulator/src/storage.rs:361-473`, `core/simulator/src/deps.rs:679-797`,
  `core/simulator/src/deps.rs:922-945`, `core/simulator/src/bucket.rs:267-290`).
- The server does not yet ship typed reply bodies, keeping `Shadow` name-keyed
  (`core/simulator/src/workload/shadow.rs:20-24`).
- `ServerAuditor` strict reply prediction applies only to serial single-client runs
  (`core/simulator/src/workload/mod.rs:218-219`).
- Seed replay equality holds only within one locked `Cargo.lock`
  (`core/simulator/src/executor/mod.rs:365-374`).
- Five live-cluster chaos scenarios fail on `master` (plus two more describing defects with
  `"Expected: pass"`), and `replicated` durability can lose unsynced writes during `full-outage`
  or `cascading-crash` (`core/integration/tests/cluster/chaos_monkey.rs:84-93`,
  `core/integration/tests/cluster/chaos_monkey.rs:156-180`).
- Conformance proxy faults cover plain TCP only, server failpoints do not exist, and agent
  mutation and differential modes are unbuilt (`rfcs/rfc-3-sdk-conformance.md:922-928`,
  `rfcs/rfc-3-sdk-conformance.md:990-991`, `rfcs/rfc-3-sdk-conformance.md:1158-1177`).
- `conformance/skips.toml` records 36 skip entries (32 PHP `#3302`, 4 Python `#3893`), several
  repeating the same missing call or paging-only limit (`conformance/skips.toml:39-289`).
- `RELEASE_COMPATIBILITY` and `PUBLISHED` are empty `&[]` at the pin; rolling-upgrade tests use
  a synthesized `1.2.0` / `1.2.1` fixture (`core/server/src/release_compatibility.rs:27`,
  `core/server/src/release_compatibility.rs:120`, `scripts/ci/scaling-compat.sh:203-222`).
- `journal`, `metadata`, `partitions`, and `common` cannot run under Miri because `compio` uses
  `io_uring` syscalls Miri does not emulate (`.github/config/components.yml:112-119`).
- `deny.toml` ignores 10 `RUSTSEC-*` advisories (4 unmaintained workspace crates and 6 `zip`
  advisories via `figlet-rs`), for review by `2027-02-27` (`deny.toml:22-41`).

## What this report does not establish

This section lists what was not executed, what was left uninspected, and where Iggy's own
documentation, commits, and code disagree.

- **Runtime execution:** Nothing in Iggy was built or run; pass rates, runtimes, live Codecov
  numbers, and current CI status were not verified.
- **Docs-versus-code contradictions observed:**
  - `core/simulator/README.md:79` lists 23 workload actions, whereas `Action` defines 28
    variants (including `DeleteSegments`, whose sampler returns nothing)
    (`core/simulator/src/workload/actions.rs:30-108`).
  - `core/simulator/README.md:204` lists five `--plane` presets, omitting `lifecycle` and
    `scaling` (`core/simulator/src/bin/workload-fuzz.rs:536-553`).
  - `min_survivors`'s doc comment says it defaults to a commit quorum, while the constructor
    sets a strict majority (`replica_count / 2 + 1`), diverging from capped `quorum_replication`
    (`core/simulator/src/workload/options.rs:298-300`,
    `core/simulator/src/workload/options.rs:334`, `core/consensus/src/impls.rs:229-240`).
  - `justfile:51-61` says it mirrors pre-merge CI Miri, yet pins `nightly-2026-10-23` without
    `server_common`, whereas CI pins `nightly-2026-11-12` and includes three unsafe
    `server_common` modules (`.github/actions/rust/pre-merge/action.yml:600-617`).
  - Commit `c2e0051c9` cites "A differential run of the conformance corpus against the Rust
    SDK", yet no differential runner exists in `core/conformance/` at the pin
    (`rfcs/rfc-3-sdk-conformance.md:926`, `rfcs/rfc-3-sdk-conformance.md:1162`).
- **Uninspected areas:** Foreign SDK unit suites under `foreign/`, Kafka gateway tests under
  `gateways/kafka/tests/`, Helm tests in `scripts/ci/test-helm.sh`, and GitHub issue or PR
  threads outside commit messages were not read.
- **Exhaustive `Instant::now()` classification:** All production `IggyTimestamp::now()` and
  `SystemTime::now()` calls in `core/` were checked; `Instant::now()` was spot-checked for
  representative production sites rather than separated from every inline test module.

## Where to look

These 20 files are the fastest entry points into Iggy's testing and verification machinery.

| File | What it shows |
| --- | --- |
| `core/simulator/src/replica.rs` | Production shard, consensus, metadata, and partition types hosted in a simulated replica. |
| `core/simulator/src/executor/mod.rs` | `DetExecutor` randomized task polling, virtual time, and FNV-1a `schedule_hash`. |
| `core/simulator/src/seeds.rs` | `SimSeeds::derive` splitting one root seed into seven independent RNG streams. |
| `core/simulator/src/packet.rs` | `PacketSimulator` delay, loss, replay, partition, clogging, and swarm profiles. |
| `core/simulator/src/storage.rs` | `SimStorage` kill vs power-loss cache rules, torn writes, and `errseq` writeback faults. |
| `core/simulator/src/storage/tests/checkpoints.rs` | Exhaustive fault-at-every-boundary storage sweep over a 4-op batch. |
| `core/simulator/src/deps.rs` | `SimClock`, `SimJournal<MemStorage>`, and `SimSuperblock` doubles plus recorded TODOs. |
| `core/simulator/src/workload/invariants.rs` | Per-tick safety, monotonicity, and wedge invariants (`Invariants::check`). |
| `core/simulator/src/workload/oracle.rs` | End-of-run `assert_converged` checks across metadata, partitions, and readback. |
| `core/simulator/src/upgrade_schedule/transfer.rs` | Simulated cross-cluster migration transfers killing the supervisor at every journal boundary. |
| `core/simulator/tests/lifecycle_seeds.rs` | Pre-merge fixed `workload-fuzz` seeds, vacuity checks, and schedule-replay comparisons. |
| `core/consensus/src/replication.rs` | Standalone 16-seed, 20,000-step randomized replication flow model with vacuity check. |
| `core/consensus/tests/handover_model/main.rs` | Bounded explicit-state handover model checker with single-guard negative controls. |
| `core/upgrade/tests/decision_model/conformance.rs` | Explicit-state migration decision traces replayed against production `upgrade::migrate`. |
| `core/clock/src/lib.rs` | The one-method `Clock::realtime` trait and `IggySystemClock` wrapper. |
| `core/conformance/src/proxy.rs` | Plain-TCP VSR frame-recording and fault-injecting conformance proxy. |
| `core/conformance/src/skips.rs` | `conformance/skips.toml` validation rules for skips, divergences, and issue links. |
| `rfcs/rfc-3-sdk-conformance.md` | Design, prototype bug findings (39 divergences), and unbuilt future work for RFC 3. |
| `core/integration/tests/cluster/chaos_monkey.rs` | Opt-in multi-node live-process chaos suite and recorded failing scenarios on `master`. |
| `.github/actions/rust/pre-merge/action.yml` | Rust pre-merge lint, `ring` ban, MSRV, `cargo-rail`, nextest sharding, and Miri setup. |
