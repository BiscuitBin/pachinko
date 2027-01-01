# Benchmark: memory, latency, and workload results

This page records the methods and result tables behind [`README.md`](./README.md)'s memory,
latency, and synthetic workload comparisons, using the record queue at commit `a12b13c` as the
baseline. Start with the run metadata and caveats below to see what the counting allocator
measures, then read the Rust layouts and numbered result tables for the full figures.

The benchmark code is never merged into the workspace. It lives in a standalone pure-`std` crate
(with its own empty `[workspace]` table depending on `crates/record-queue` by path, built offline)
on a local branch (`spike/t100-highest-rank-bench`) that is kept locally and not published,
outside `crates/record-queue` so that its counting global allocator (`unsafe impl GlobalAlloc`)
does not touch the workspace's `unsafe_code = "forbid"` gate.

## Run metadata

These settings cover the main benchmark run; the spike branch is kept locally and is not
published. Separate probes and derived estimates are identified where they appear.

| Field | Value |
| --- | --- |
| Base commit SHA (ticket branch) | `a12b13c9281d5e97e315f0ea3867b99d3d80a8a5` |
| Spike branch | `spike/t100-highest-rank-bench` (commit `be9b66b`, folder `spikes/highest-rank/bench/`) |
| One-command offline rebuild | `sh run_all.sh` (runs `cargo test --offline -- --test-threads=1` — tests run one at a time because the counting allocator is shared across threads — `cargo build --release --offline`, `t100-highest-rank-bench --out out`, and all six `/usr/bin/time -l t100-highest-rank-bench --rss-probe <mode>` probes) |
| Default CLI suites (`--only`, `--repeats 3`) | `instruments`, `small`, `priority4`, `mvp`, `pockets`, `plainfifo`, `final4` (optional deeper suites: `memory`, `memory10m`, `workloads`, `latency`) |
| Exit status | `0` across all suites and probes |
| Repetitions per case | `3` (median reported; min–max spreads given for timed runs) |
| Operating system | `macOS 26.4 (25E246)` (`aarch64`) |
| CPU | `Apple M5 Pro` |
| RAM | `68,719,476,736 bytes` (64 GiB) |
| `rustc --version` | `rustc 1.99.1 (58cf8f9c3 2026-10-13)` |
| Allocator | `CountingAlloc` wrapping `std::alloc::System` (macOS `libmalloc`) |

**Measurement caveats:**

- `CountingAlloc` counts exact requested heap bytes (`Layout::size()`) and live allocation
  blocks, not OS allocator size-class rounding (macOS `libmalloc` rounds small allocations
  to 16-byte quanta). Standalone `--rss-probe` runs under `/usr/bin/time -l` report OS
  maximum resident set size (RSS) alongside requested bytes at one million keys.
- Apple Silicon Mach clock tick granularity (~41.67 ns on a 24 MHz counter) quantizes
  single-call `p50` publish timings below ~100 ns; mean nanoseconds over 50,000 samples
  and tail percentiles (`p95`, `p99`, `max`) are reported alongside `p50`.
- All traffic workloads are synthetic and deterministic; nothing ran on production traffic
  and `libpachinko` was evaluated from its specification rather than run.
- `LeanCacheGuard`'s open-addressed hash table explicitly supplies a fixed seed
  (`HASH64_SEED`); its linear-time collision slowdown was argued from source rather than
  benchmarked with colliding keys. At `cap = 1,000,000`, it preallocates ~40.39 MB of
  total fixed storage (`8,388,608 B` for the `2,097,152`-slot `u32` index plus entry
  arrays `keys`, `ranks`, `prev`, and `next`; key string payloads allocate as keys arrive).

## Measurement method

- **Counting global allocator:** `CountingAlloc` wraps `std::alloc::System` and records
  `live_bytes`, `peak_bytes`, `live_allocs`, `total_allocs`, `total_deallocs`, and
  `total_reallocs` via `AtomicUsize`. Each measured block resets `peak_bytes` before
  running and reports exact deltas.
- **Settled rules in the queue wrapper and models:** Ranks are incomparable between keys;
  correctness and forgetting never read a clock; nacked records count as provided; one
  history per queue; unsettled redelivery of the same unfinished version is not a fault.
  When a model has a remembered departure rank `R` for a key with no live record, the
  queue wrapper sheds a lower publish (`rank < R`) as stale with its payload and refuses
  an equal publish (`rank == R`) with `EqualRank` (`NoGuard` remembers nothing, and
  bounded models miss forgotten keys). On re-entry the wrapper checks the live record
  first, and models that store history keep their entry until overwritten or evicted.
- **Headline measure:** Every option is scored on its own run by how often it answers a
  publish differently from a queue that never forgets given the same past up to that
  publish: lower rank let in, equal rank let in, or good record refused. Delivered
  regressions are tracked by unique publish `version_id` so unsettled redeliveries count
  as zero faults.
- **Steady-state replacement rule:** The oldest-first and packed-block sweeps in section 2 use ten
  full replacements of the store for shorter keys, and two for 256-byte and 1,024-byte keys. This
  exposes hash-table tombstone doubling and verifies stability. Two maps and blocks of maps use
  separate turnover runs.

## Workloads and seeds

All random draws use a deterministic `SplitMix64` PRNG (step `0x9e37_79b9_7f4a_7c15` with standard
`mix64` finalizer). The returning traces in section 6 pick busy keys with a precomputed discrete
Zipf sampler (`s = 1.05`). Lateness varies by trace. Section 6 uses a shifted Pareto Type II (Lomax)
sampler, `scale * (u^(-1/alpha) - 1)` where `u in (0, 1)`. Simulated timestamps drive event arrival
and lateness only; no retention option reads a clock.

- **Key generation (1M memory sweeps):** Rising keys are zero-padded sequential strings of
  exact byte length `L`. Random-order keys prefix each key with `mix64(id)` in hex (a
  bijection on `u64`), giving uniform lexicographic insertion order (~70% `BTreeMap` leaf
  fill) with guaranteed distinctness.
- **Benchmark hashing (`rng.rs`):** `LeanCacheGuard` and 64-bit digests use 64-bit FNV-1a +
  `mix64`; 128-bit digests use two independent 64-bit FNV-1a passes (second pass over
  reversed bytes + length) + `mix64`. These fixed digests are benchmark-only
  implementations used to measure layout costs, not cryptographic collision guarantees.

The table lists the seeds and settings of the named workloads and traces. The auxiliary `W1`–`W4`
traces are on the local unpublished branch `spike/t100-highest-rank-bench`.

| Suite / stream | Seed | Parameters | Purpose |
| --- | ---: | --- | --- |
| `ephemeral_16B` (`--only final4`) | `1101` | `600 s`, `100/s`, `revisit 0%`, `late 25%`, `equal 10%`, Pareto `scale=15 s, alpha=1.2`, `16 B` keys, `256 KiB` target | Equal-peak-bytes comparison (short ephemeral keys) |
| `returning_16B` (`--only final4`) | `1102` | Same as `1101` with `revisit 80%` over `1,500`-key Zipf (`s=1.05`) hot set | Equal-peak-bytes comparison & compact parity (`85,618` steps) |
| `ephemeral_256B` (`--only final4`) | `1201` | Same as `1101` with `256 B` keys, `1 MiB` target | Equal-peak-bytes comparison (long ephemeral keys) |
| `returning_256B` (`--only final4`) | `1202` | Same as `1102` with `256 B` keys, `1 MiB` target | Equal-peak-bytes comparison & compact parity (`84,977` steps) |
| `lean_returning_200k` (`--only final4`) | `4258`, `4306` | `4242 + L` (`L = 16, 64`), `cap = 10,000`, `H = 2,000`, `80%` hot, `200,000` ops | Compact-index returning-key parity & clean memory |
| `returning_distinct` (`--only plainfifo`) | `10101` | `9001 + N + H` (`N = 1,000`, `H = 100`), `80%` hot-selection probability, 151 samples after warmup | Distinct-key retention under returning traffic |
| `W1`–`W4` standard traces (on branch) | `101`, `202`, `303`, `404` | `3,600 s` at `20/s` (`W1` uniform `60 s`, `W2` Pareto, `W3` `80%` returning `H=1,000`); `W4` `1,800 s` `10x` burst | Auxiliary workload traces on `spike/t100-highest-rank-bench` |
| Small traces & hand traces (`T1`–`T9`) | `0`, `2002`, `3003` | `trace_01_readable` (13 steps), `trace_02_medium`, `trace_03_full_lifecycle` (+10-step preamble), plus `T1`–`T9` | Exact step-by-step verification and reference counts |

## Rust types, layouts, and audited model line counts

Confirmed struct sizes on `rustc 1.99.1`:

- `(u128, i64)`: 32 bytes (`align 16`, 8 bytes of padding wasted)
- `([u64; 2], i64)`: 24 bytes (`align 8`, zero padding)
- `([u8; 12], i64)`: 24 bytes (`align 8`); parallel arrays `Vec<[u8; 12]>` + `Vec<i64>`:
  20 bytes per key (zero padding)

Audited non-blank, non-comment, non-attribute lines in `models.rs` (excluding tests and
measurement helpers, including required helper code consistently across models, plus
~22 shared queue-seam lines in `policy.rs`):

- **Remember every key** (`UnboundedBTreeGuard`): **20** lines
- **Two maps** (`TwoMapsGuard`): **42** lines
- **Recent keys, oldest first — plainest** (`PlainBTreeFifoGuard` + `PlainKey`): **64** lines (53 + 11)
- **Blocks** (`GenerationsMapsGuard` + `PlainKey`): **74** lines (63 + 11)
- **Recent keys, oldest first — linked** (`BTreeCacheGuard` + `PlainKey`): **104** lines (93 + 11)
- **Packed blocks** (`BTreeFrozenGenerationsGuard` + `PlainFrozenBlock` + `FrozenRanks` + `PlainKey`): **151** lines (66 + 49 + 25 + 11)
- **Recent keys, oldest first — compact index** (`LeanCacheGuard` + `LeanKeySlot`): **180** lines (a real implementation needs more for incremental growth and bounded lookup time)

Exact Rust structs for the benchmarked options (from the local unpublished branch
`spike/t100-highest-rank-bench`):

```rust
// Key encodings
pub struct PlainKey(pub Arc<str>);
pub struct Hash128Key(pub [u64; 2]);   // align 8, avoids u128 padding
pub struct Hash96Key(pub [u8; 12]);    // 20 B/key in parallel arrays with i64
pub struct Hash64Key(pub u64);

// Do nothing in the queue (today)
pub struct NoGuard;

// Remember every key (exact BTreeMap)
pub struct UnboundedBTreeGuard {
    map: BTreeMap<String, i64>,
}

// Two maps (active BTreeMap rotated into read-only previous at limit; queries check current first)
pub struct TwoMapsGuard {
    limit: Option<usize>,
    current: BTreeMap<String, i64>,
    previous: BTreeMap<String, i64>,
}

// Recent keys, oldest first — plainest form (two sorted maps sharing Arc<str>, checked u64 counter)
pub struct PlainBTreeFifoGuard<K: KeyCodec> {
    cap: usize,
    next_seq: u64,
    by_key: BTreeMap<K, (i64, u64)>,
    by_order: BTreeMap<u64, K>,
}

// Recent keys, oldest first — linked order over BTreeMap
pub struct BTreeCacheGuard<K: KeyCodec> {
    cap: usize,
    map: BTreeMap<K, u32>,
    keys: Vec<Option<K>>,
    ranks: Vec<i64>,
    prev: Vec<u32>,
    next: Vec<u32>,
    head: u32,
    tail: u32,
}

// Recent keys, oldest first — compact open-addressed u32 index + parallel arrays
pub struct LeanCacheGuard<K: LeanKeySlot> {
    cap: usize,
    len: usize,
    high_water: u32,
    keys: Vec<K>,         // Box<str> for plain keys; Hash128Key for 128-bit digest
    ranks: Vec<i64>,
    prev: Vec<u32>,
    next: Vec<u32>,
    head: u32,
    tail: u32,
    index: Vec<u32>,      // 2,097,152 u32 slots (8.39 MB); ~40.39 MB total prealloc with entry arrays at cap=1M
    mask: usize,
}

// Packed blocks (BTreeMap open block drained in sorted linear pass into packed arrays)
pub struct BTreeFrozenGenerationsGuard<B: FrozenBlockOps> {
    num_closed: usize,
    block_entries: usize,
    allow_pack_i32: bool,
    active: BTreeMap<B::ActiveKey, i64>,
    closed: VecDeque<B>,
}

pub enum FrozenRanks { I64(Vec<i64>), I32(Vec<i32>) }
pub struct PlainFrozenBlock   { offsets: Vec<u32>, bytes: Vec<u8>, ranks: FrozenRanks }
pub struct Hash128FrozenBlock { keys: Vec<[u64; 2]>, ranks: FrozenRanks }
pub struct Hash96FrozenBlock  { keys: Vec<[u8; 12]>, ranks: FrozenRanks }
pub struct Hash64FrozenBlock  { keys: Vec<u64>,      ranks: FrozenRanks }
```

## Instrument checks

All instrument checks exited `0` (`all_passed: true`):

- **Allocator calibration:** `1 MiB Vec<u8>` measured `1,048,576 B` / `1` alloc (expected
  `1,048,576 B` / `1`), and `1,000 x 64 B String` measured `88,000 B` / `1,001` allocs
  (expected `88,000 B` / `1,001`); both returned cleanly to baseline after drop.
- **Hand-checked traces (`T1`–`T9`):** All 9 traces passed for exact map, oldest-first
  (linked, plain two-`BTreeMap`, and compact), two maps (`N=1`, `N=2`, unset), and
  single-block generations (ruled-out cross-key rank floor and TTL columns skipped).
- **Post-forgetting chain check:** Both oldest-first (`N=1`) and two maps (`N=1`)
  reproduced the two lower-rank delivery faults (`a@9` forgotten -> `a@4` enters and
  leaves -> `a@6` enters).
- **Control runs (831 publishes, 500 for keys that had left):** Exact `BTreeMap` oracle
  scored `0` differences (`0` lower, `0` equal, `0` wrong rejections). Deliberately broken
  inverted model scored `497` differences (`99.4%` of publishes for keys that had left:
  `112` lower let in, `65` equal let in, `320` wrong rejections).

## Raw results

### 1. Baseline drained `RecordQueue` check

An empty newly created `RecordQueue<(), ()>` requests **16 bytes** on the heap. After inserting and
draining records via `end()`, it retains **824 bytes** (`+808 bytes` for an empty `BTreeMap` root
leaf left by `BTreeMap::extract_if`). Over 100,000 drained queues those leaves total about **81 MB**
before any rank history is added. Section 8 measured `91.20 MB` for its full drained setup.

### 2. One-million-key memory scaling and steady-state replacement

These figures show requested heap bytes per key of capacity at `1,000,000` keys. Results were
identical across all 3 repeats. The unbounded map was measured after filling. The oldest-first and
packed-block runs used 10 full replacements for shorter keys and 2 at 256 B and 1,024 B. Two maps
and blocks of maps used separate turnover runs. Rows mark peak or at-rest values where both appear.

| Option / backend | Order | 8 B | 16 B | 32 B | 64 B | 256 B | 1,024 B | Notes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Remember every key (`BTreeMap<String, i64>`) | rising | — | 79.62 | 95.62 | 127.62 | 319.62 | 1,087.62 | `Box<str>`: 64.95 (16 B), 112.95 (64 B) — saves 15 B/key |
| Remember every key (`BTreeMap<String, i64>`) | random | — | 66.65 | 82.65 | 114.65 | 306.65 | 1,074.65 | `Box<str>`: 54.90 (16 B), 102.90 (64 B) — saves 12 B/key |
| Two maps — after drop / peak (`String`) | rising | — | 79.62 / 159.24 | 95.62 / 191.24 | 127.62 / 255.24 | 319.62 / 639.24 | 1,087.62 / 2,175.24 | 0 growth over 30 turnovers |
| Two maps — after drop / peak (`String`) | random | — | 66.63 / 133.28 | 82.63 / 165.28 | 114.63 / 229.28 | 306.63 / 613.28 | 1,074.63 / 2,149.28 | 2x entries right before drop |
| Recent keys, oldest first — plainest (2 `BTreeMap`s) | rising | — | 144.57 | 160.57 | 192.57 | 384.57 | 1,152.57 | 1.00x churn ratio |
| Recent keys, oldest first — plainest (2 `BTreeMap`s) | random | — | 134.03 | 150.03 | 182.03 | 373.99 | 1,141.99 | 132–134 B (16 B: 131.60 filled, 134.03 churned), 180–182 B (64 B: 179.60 filled, 182.03 churned); 1.02x after 10x churn |
| Recent keys, oldest first — linked `BTreeMap` | rising | 98.51 | 106.51 | 122.51 | 154.51 | 346.51 | 1,114.51 | Measured at every key length (1.00x churn ratio) |
| Recent keys, oldest first — compact index (plain) | rising | 48.39 | 56.39 | 72.39 | 104.39 | 296.39 | 1,064.39 | 1.00x churn; 40.39 MB prealloc (8.39 MB index + entry arrays) at cap=1M |
| Recent keys, oldest first — `std::HashMap` (comparison) | rising | — | 170.41 (222.84 peak) | — | 218.41 (270.84 peak) | — | — | Filled 117.98 / 165.98; 1.44x steady, 1.89x peak at 16 B (1.32x / 1.63x at 64 B, no spare room) |
| Blocks (`G = 4` closed `BTreeMap`s, rest / peak) | rising | — | 80.95 / 101.19 | — | 128.95 / 161.19 | — | — | Does not hold full `N` when keys return |
| Blocks (`G = 10` closed `BTreeMap`s, rest / peak) | rising | — | 80.95 / 89.04 | — | 128.95 / 141.84 | — | — | Does not hold full `N` when keys return |
| Packed blocks (`G = 10` closed, plain; rest / before / peak) | rising | 20.00 / 27.30 / 29.30 | 28.00 / 36.10 / 38.90 | 44.00 / 53.70 / 58.10 | 76.00 / 88.90 / 96.50 | 268.00 / 300.10 / 326.90 | 1,036.00 / 1,144.89 / 1,248.50 | 32 allocs at rest; 1,024 B peak exceeds oldest-first |

These fixed-width stored-hash runs used 16-byte input keys in rising order, `1,000,000` keys of
capacity and 10 full replacements. The stored width is the same for any input key length.

| Option / hash width | At rest (B/key) | Before pack (B/key) | Peak (B/key) | Live allocs at rest |
| --- | ---: | ---: | ---: | ---: |
| Packed blocks (`G = 10` closed, 128-bit hash) | 24.00 | 27.88 | 30.31 | 22 |
| Packed blocks (`G = 10` closed, 96-bit hash) | 20.00 | 23.24 | 25.27 | 22 |
| Packed blocks (`G = 10` closed, 64-bit hash) | 16.00 | 18.73 | 20.33 | 22 |
| Recent keys, oldest first — compact (128-bit hash) | 40.39 | — | 40.39 | 6 |
| Recent keys, oldest first — compact (64-bit hash) | 32.39 | — | 32.39 | 6 |
| Recent keys, oldest first — linked (128-bit hash) | 75.97 | — | 76.02 | 139,563 |
| Recent keys, oldest first — linked (64-bit hash) | 55.32 | — | 55.34 | 139,624 |

### 3. OS RSS cross-checks at 1,000,000 keys (`/usr/bin/time -l`)

These probes compare requested heap with OS maximum resident set size (RSS) and peak footprint for
the one-million-key configurations. The two-map probe held 1,999,999 entries at its measurement
point. Standalone `--rss-probe` runs record requested heap at the end and OS maxima; requested
heap peaks were not separately measured for the first four probes (`—`). Packed-block requested
heap peaks come from the separate `priority4` rolling-layout run. Independent unbounded sorted-map
RSS probes observed roughly 6 to 12% above requested heap for their tested settings.

| Probe mode | Requested heap (end) | Requested heap (peak, `priority4`) | Live allocs | OS max RSS | OS peak footprint | RSS / requested ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `unbounded_btree_16` (`BTreeMap<String, i64>`) | 79.62 MB | — | 1,166,664 | 86.38 MB | 85.54 MB | 1.085x (end) |
| `unbounded_btree_64` (`BTreeMap<String, i64>`) | 127.62 MB | — | 1,166,664 | 134.59 MB | 133.76 MB | 1.055x (end) |
| `two_maps_peak_16` (1,999,999 entries) | 159.24 MB | — | 2,333,327 | 170.70 MB | 169.89 MB | 1.072x (end) |
| `btree_fifo_16` (linked, clean) | 106.51 MB | — | 1,166,668 | 114.41 MB | 105.15 MB | 1.074x (end) |
| `frozen_plain_16` (10 closed blocks) | 28.00 MB | 38.90 MB | 31 | 39.19 MB | 38.36 MB | 1.008x (peak) |
| `frozen_hash128` (10 closed blocks) | 24.00 MB | 30.31 MB | 21 | 30.75 MB | 29.92 MB | 1.015x (peak) |

### 4. Planning estimates: time until remember-every-key fills 1, 4, and 16 GB

To estimate these times, divide the heap budget (`1 GB = 10^9 B`) by the measured bytes per key of a
`BTreeMap<String, i64>` filled in rising order. Then divide that key count by the steady rate of keys
that leave for the first time. These are planning estimates and never part of the queue's promise.
Separate probes of the unbounded sorted map observed resident memory about 6 to 12% above requested
heap for their tested settings.

| Key length | Measured B/key | Rate = 1/s (1 / 4 / 16 GB) | Rate = 10/s (1 / 4 / 16 GB) | Rate = 100/s (1 / 4 / 16 GB) | Rate = 1,000/s (1 / 4 / 16 GB) | Rate = 10,000/s (1 / 4 / 16 GB) |
| --- | ---: | --- | --- | --- | --- | --- |
| 16 B | 79.62 B | 145 d / 581 d / 2,326 d | 14.5 d / 58.1 d / 232.6 d | 34.9 h / 5.8 d / 23.3 d | 3.5 h / 14.0 h / 2.3 d | 20.9 m / 1.4 h / 5.6 h |
| 32 B | 95.62 B | 121 d / 484 d / 1,937 d | 12.1 d / 48.4 d / 193.7 d | 29.1 h / 4.8 d / 19.4 d | 2.9 h / 11.6 h / 1.9 d | 17.4 m / 1.2 h / 4.6 h |
| 64 B | 127.62 B | 91 d / 363 d / 1,451 d | 9.1 d / 36.3 d / 145.1 d | 21.8 h / 3.6 d / 14.5 d | 2.2 h / 8.7 h / 1.5 d | 13.1 m / 52.2 m / 3.5 h |
| 256 B | 319.62 B | 36 d / 145 d / 579 d | 3.6 d / 14.5 d / 57.9 d | 8.7 h / 1.4 d / 5.8 d | 52.1 m / 3.5 h / 13.9 h | 5.2 m / 20.9 m / 1.4 h |
| 1,024 B | 1,087.62 B | 10.6 d / 42.6 d / 170.3 d | 25.5 h / 4.3 d / 17.0 d | 2.6 h / 10.2 h / 1.7 d | 15.3 m / 1.0 h / 4.1 h | 1.5 m / 6.1 m / 24.5 m |

### 5. Returning-key distinct-key retention (`N = 1,000`, 151 samples after warmup)

These runs measure the number of distinct keys retained with a configured `N` of `1,000`. The
workload selects from 100 busy keys with an 80% hot-selection probability and uses brand-new keys
for the remaining 20%. Two maps can retain more than `N`.

| Option | Min distinct keys | Mean distinct keys | Max distinct keys | Bytes / distinct key at end |
| --- | ---: | ---: | ---: | ---: |
| Recent keys, oldest first (plainest) | 1,000 | 1,000.0 | 1,000 | 153.4 B |
| Two maps (`G = 1` closed map) | 1,009 | 1,445.7 | 1,895 | 99.5 B |
| Blocks (`G = 4` closed maps) | 702 | 777.2 | 849 | 138.3 B |
| Blocks (`G = 10` closed maps) | 383 | 414.9 | 448 | 224.4 B |
| Packed blocks (`G = 4`, plain) | 702 | 777.2 | 849 | 77.3 B |
| Packed blocks (`G = 10`, plain) | 383 | 414.9 | 448 | 117.0 B |
| Packed blocks (`G = 10`, 128-bit hash) | 383 | 414.9 | 448 | 62.0 B |

### 6. Equal-peak-bytes workload comparison and compact-index parity

For each of four synthetic traces, the capacity of each layout was chosen to get close to the same
estimated history peak. The estimate subtracts the peak of a separate run without a rank memory from
the total peak. The target was `262,144 B` (`256 KiB`) for 16-byte keys and `1 MiB` for 256-byte
keys. Linked oldest-first reached `280,970 B` (+7.18%) and `280,026 B` (+6.82%) in the 16-byte
traces. No good record was refused in any row. Because the Pareto delays are invented, compare the
layouts only within a trace.

| Workload (budget) | Option | Calibrated `N` | Estimated history peak | Differences (lower + equal) | Share of lower & equal ranks for keys that left |
| --- | --- | ---: | ---: | ---: | ---: |
| Ephemeral 16 B (`256 KiB`) | Two maps | 1,709 | 261,968 B | 5,655 (3,987 + 1,668) | 29.49% |
| Ephemeral 16 B (`256 KiB`) | Oldest first — plainest | 1,820 | 258,867 B | 7,400 (5,210 + 2,190) | 38.59% |
| Ephemeral 16 B (`256 KiB`) | Oldest first — linked | 2,095 | 280,970 B | 6,618 (4,654 + 1,964) | 34.51% |
| Ephemeral 16 B (`256 KiB`) | Oldest first — compact | 4,690 | 257,183 B | 2,967 (2,118 + 849) | 15.47% |
| Returning 16 B (`256 KiB`) | Two maps | 1,842 | 263,904 B | 398 (294 + 104) | 2.43% |
| Returning 16 B (`256 KiB`) | Oldest first — plainest | 1,983 | 261,987 B | 657 (493 + 164) | 4.02% |
| Returning 16 B (`256 KiB`) | Oldest first — linked | 2,138 | 280,026 B | 561 (417 + 144) | 3.43% |
| Returning 16 B (`256 KiB`) | Oldest first — compact | 4,685 | 257,199 B | 71 (51 + 20) | 0.43% |
| Ephemeral 256 B (`1 MiB`) | Two maps | 1,682 | 1,053,840 B | 5,907 (4,223 + 1,684) | 30.35% |
| Ephemeral 256 B (`1 MiB`) | Oldest first — plainest | 2,731 | 1,037,195 B | 5,395 (3,864 + 1,531) | 27.72% |
| Ephemeral 256 B (`1 MiB`) | Oldest first — linked | 3,022 | 1,065,802 B | 4,887 (3,503 + 1,384) | 25.11% |
| Ephemeral 256 B (`1 MiB`) | Oldest first — compact | 3,554 | 1,047,927 B | 4,184 (2,993 + 1,191) | 21.49% |
| Returning 256 B (`1 MiB`) | Two maps | 1,695 | 1,048,136 B | 466 (352 + 114) | 2.89% |
| Returning 256 B (`1 MiB`) | Oldest first — plainest | 2,820 | 1,048,211 B | 288 (221 + 67) | 1.79% |
| Returning 256 B (`1 MiB`) | Oldest first — linked | 3,022 | 1,061,146 B | 254 (196 + 58) | 1.57% |
| Returning 256 B (`1 MiB`) | Oldest first — compact | 3,544 | 1,047,767 B | 168 (123 + 45) | 1.04% |

- **Compact-index parity checks:**
  - **Queue-trace parity (`cap = 2,000`):** Matched plainest oldest-first's publish
    answers, pulls, and retained counts at every step across `85,618` returning 16 B
    steps (`647` differences against never forgetting on the same past) and `84,977`
    returning 256 B steps (`585` differences against never forgetting) — `170,595` queue
    steps total.
  - **Separate guard-level returning-key test (`cap = 10,000`):** Matched plainest
    oldest-first's guard queries and retained counts across `200,000` operations each at
    16 B and 64 B key widths (`10,000` distinct keys retained at end).

### 7. Publish latency, batch `end()` latency, and block drop / pack pauses

These publish timings measure brand-new 32-byte keys across 50,000 samples per run, reporting the
median of each statistic across 3 runs on an Apple M5 Pro.

| Option | Prepopulated 100k (`p50` / `mean` / `p99` ns) | Prepopulated 1M (`p50` / `mean` / `p99` ns) |
| --- | ---: | ---: |
| Do nothing (`none`) | 83 / 71 / 167 | 83 / 70 / 167 |
| Remember every key (1 `BTreeMap`) | 458 / 484 / 917 | 750 / 828 / 1,417 |
| Recent keys, oldest first — plainest (2 `BTreeMap`s) | 334 / 365 / 750 | 750 / 771 / 1,250 |
| Two maps (2 `BTreeMap`s; holding 1.5M at 1M cap) | 708 / 793 / 1,667 | 1,292 / 1,314 / 2,000 |
| Blocks (11 `BTreeMap`s) | 1,542 / 1,630 / 2,917 | 5,375 / 5,498 / 10,250 |
| Packed blocks — plain (10 closed + 1 open) | 2,042 / 2,559 / 11,917 | 3,209 / 3,407 / 7,125 |
| Packed blocks — 128-bit hash (10 closed + 1 open) | 750 / 885 / 3,208 | 1,958 / 2,039 / 4,500 |

- **Steady single-key evict + remember latency (median of 3 runs):**
  - `100k` cap: plainest oldest-first `p50 = 667 ns` (`mean 779 ns`, `p99 1,666 ns`);
    linked oldest-first `p50 = 417 ns` (`mean 440 ns`, `p99 750 ns`).
  - `1M` cap: plainest oldest-first `p50 = 1,292 ns` (`mean 1,341 ns`, `p99 2,709 ns`);
    linked oldest-first `p50 = 1,125 ns` (`mean 1,170 ns`, `p99 2,666 ns`).

These timings measure total time for a single `end()` removing 1,000 or 10,000 random-order
16-byte keys at a configured cap of `1,000,000`, reporting the median and `[min–max]` range across
3 runs. Two-maps histories start at different occupancies to trigger or avoid turnover.

| Option | 1,000 keys removed | 10,000 keys removed |
| --- | ---: | ---: |
| Two maps (no turnover) | 0.56 ms [0.48–0.59] | 4.90 ms [4.75–9.32] |
| Two maps (triggers drop of 1M-entry older map) | **50.42 ms** [30.57–55.31] | **36.95 ms** [36.51–37.97] |
| Recent keys, oldest first — plainest | 1.42 ms [1.27–1.94] | 15.25 ms [15.15–20.92] |
| Recent keys, oldest first — linked | 1.16 ms [0.94–1.23] | 12.57 ms [12.34–13.63] |
| Recent keys, oldest first — compact | 0.51 ms [0.50–0.63] | 6.43 ms [5.48–7.46] |

- **Standalone map drop & block pack pauses (3 repeats, outside a queue):**
  - Dropping `two_maps` older `BTreeMap<String, i64>` (rising order): `1.04 ms` [1.04–1.04]
    at 100k 16 B keys; `10.91 ms` [10.30–12.35] at 1M 16 B keys; `12.72 ms` [11.70–17.32]
    at 1M 64 B keys. Standalone random-order map drops took `5–6 ms` (100k 32 B keys) and
    `34–44 ms` (1M 32 B keys); separate queue-integrated 16 B runs measured a `50 ms`
    median inside `end()` (table above) and up to `102 ms` in one run.
  - Linear no-sort packing from sorted `BTreeMap` into packed block (100k 16 B keys):
    `1.49 ms` [1.48–2.11] plain (`0.58 ms` [0.55–0.62] 128-bit hash), vs. `5.57 ms`
    [5.48–5.76] sorting from `HashMap`; dropping an old packed block took less than `1 µs`.

### 8. Multi-pocket scaling (100,000 queues)

These runs model 100,000 pockets with 32-byte record keys. The shared store uses 65-byte test keys,
which allow for a 33-byte pocket name prefix. Its total adds the separately measured baseline of
drained queues to the heap of the shared store. The table shows selected rows, with the median of 3
identical repeats.

| Scenario | Layout | Option | Total heap | History delta vs. `none` | Delta B / key | Live allocs |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 0 keys (never used) | per pocket | `none` | 10.40 MB | 0 B | — | 100,001 |
| 0 keys (drained) | per pocket | `none` | 91.20 MB | 0 B | — | 200,001 |
| 1 key/pocket (100k keys) | per pocket | `unbounded_map:btree` | 133.60 MB | 42.40 MB | 424.0 B | 400,001 |
| 1 key/pocket (100k keys) | per pocket | `two_maps` | 137.60 MB | 46.40 MB | 464.0 B | 400,001 |
| 1 key/pocket (100k keys) | per pocket | `fifo:btree` (linked) | 145.60 MB | 54.40 MB | 544.0 B | 800,001 |
| 1 key/pocket (100k keys) | shared store | `unbounded_map:btree` | 104.06 MB | 12.86 MB | 128.6 B | 316,668 |
| 1 key/pocket (100k keys) | shared store | `two_maps` | 104.06 MB | 12.86 MB | 128.6 B | 316,668 |
| 1 key/pocket (100k keys) | shared store | `fifo:btree` (linked) | 108.29 MB | 17.09 MB | 170.9 B | 316,672 |
| 1 key/pocket (100k keys) | shared store | `packed blocks` (plain / 128b) | 98.90 / 93.60 MB | 7.70 / 2.40 MB | 77.0 / 24.0 B | ~200,030 |
| 10 keys/pocket (1M keys) | per pocket | `unbounded_map:btree` | 162.40 MB | 71.20 MB | 71.2 B | 1,300,001 |
| 10 keys/pocket (1M keys) | shared store | `unbounded_map:btree` | 219.82 MB | 128.62 MB | 128.6 B | 1,366,666 |
| 10 keys/pocket (1M keys) | shared store | `packed blocks` (plain / 128b) | 168.20 / 115.20 MB | 77.00 / 24.00 MB | 77.0 / 24.0 B | ~200,030 |
| 100 keys/pocket (10M keys) | per pocket | `unbounded_map:btree` | 1,068.00 MB | 976.80 MB | 97.7 B | 11,900,001 |
| 100 keys/pocket (10M keys) | shared store | `unbounded_map:btree` | 1,377.39 MB | 1,286.19 MB | 128.6 B | 11,866,666 |
| 100 keys/pocket (10M keys) | shared store | `packed blocks` (plain / 128b) | 861.20 / 331.20 MB | 770.00 / 240.00 MB | 77.0 / 24.0 B | ~200,030 |

*(Separate workload — independent 16-byte single-key check without a pocket name prefix
across 100,000 pockets, history only: 41 MB for per-pocket maps at 408 B/key vs. 8 MB for
one shared map at 80 B/key.)*

## Appendix: Information-theoretic lower bounds

- **Exact history lower bound:** Remembering `n` distinct keys drawn from a universe of
  `U` possible keys together with their exact 64-bit ranks requires at least
  `log2 C(U, n) + 64n` bits. Keeping wrong refusals of returning keys rare also requires
  roughly 64 bits of rank information per key.
- **Never refusing good records (mirror bound):** Any structure using `b` bits that never
  refuses a good record must, for some history of `n` keys leaving at one rank (or on
  average over uniformly chosen histories), let through at least
  `1 - b / (n log2(U / n))` of late lower ranks when each remembered key is equally likely
  to return at a fixed lower rank.
