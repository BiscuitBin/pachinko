# Keeping ranks strictly increasing after a key's record leaves

How `record-queue` (with `record-queue-py`) and `libpachinko` keep ranks strictly
increasing across newly provided versions after a record leaves, in bounded memory.
Sources: [`prior-art.md`](./prior-art.md); layouts and figures:
[`benchmark.md`](./benchmark.md) (branch `spike/t100-highest-rank-bench`).

## Recommendations (researchers' view — nothing is decided)

**One promise for both recommendations.** The goal is strictly increasing ranks across
newly provided versions per key. In bounded memory, the queue remembers the rank recorded
when each of at least the last `N` different keys most recently left, counting each by
its latest departure. Once a forgotten key lets an old record back in, the rank kept is
the last one handed out, not the highest ever. For a remembered key, a lower rank uses
each queue's stale path (`record-queue` hands the shed record back in the answer;
`libpachinko` keeps it as a `Discard` and answers `stale`) and an equal rank is refused,
as while queued. No clock; never compare ranks across keys. State "at least `N`" from day
one, so that a limit can come later without breaking a promise.

### What to build first, in two steps

1. **Remember every key.** One sorted map (`BTreeMap`) from key to rank. Five rules
   change per spec; no new call, setting, or answer kind. Matches never forgetting
   (atomic removal/storage, live state checked first) and stays in tests as reference.
   While a key's departure is remembered, a stale or refused publish does not touch a
   pocket, so a late old rank will not revive an idle or parked pocket, as it does today.
   Safe alone only while keys between restarts fit in memory (16-byte fill times in table
   below).
2. **Add the limit: "recent keys, oldest first", plainest form.** A second sorted map
   holds leaving order; past `N`, the oldest goes. Exact last `N` different keys, no
   whole-map drop during ordinary eviction (batches still scale). 1M rising keys take
   145–193 MB (16–64 B), ~17 min at 1,000/s. Build before the first long-running
   service. Counting keys bounds bytes only with bounded key length; keeping every key
   from one hold end needs `N` >= batch size (neither spec caps held-set size).

**Runner-up: two maps.** 42 lines vs 64. On the two mostly-new streams at similar peak
memory ([`benchmark.md`](./benchmark.md)), it let in fewer old ranks at 16 B (29.5% vs
38.6%; flipped at 256 B, 30.3% vs 27.7%). Not chosen because dropping the older map stops
the queue: 34–44 ms standalone (1M random 32-byte keys), growing with `N`.

### Best design on its merits

**Recent keys, oldest first, exact `N`, with a compact index.** 180 lines in the model,
and more in a real one. Scaled memory is an estimate: for a large full table, steps give
54–59 B/key at 16 B by `N` (56 at 1M, 104 at 64 B). Differed least across the four
similar-peak streams and at cap 2,000 matched plainest across 170,595 returning steps;
kept exact last `N` in every test, so it can replace plainest later. Two gaps: fixed-seed
hash table lets colliding keys slow lookups to linear time (randomness forbidden in
`record-queue`), and index/entry arrays preallocate (~40 MB empty at 1M; key bytes
allocate on arrival).

**Dissent among the researchers:** oldest first with a linked order (107 and 155 bytes)
is better — no hashing, nothing to solve, safe step between.

**When to move on:** when `N` times bytes/key exceeds budget. At 1,000 different 16-byte
keys leaving/s, one day (86.4M) requests 12.5 GB plainest, 9.2 GB linked, or ~4.9 GB
linear estimate compact (observed sorted-map RSS: 6–12% higher).

**Only if memory becomes the problem:** packed blocks (39 bytes) lose keys when keys
return. A stored hash helps long keys at the price of rare wrong answers; a collision
compares the ranks of two keys, which the maintainer ruled out ("Ranks are not comparable
between keys!"), so any width needs an exception (about 3 in `10^22` per day for an ideal
128-bit hash at one billion keys and 1,000/s).

## What goes wrong today

While a key is live (commit `a12b13c`), lower ranks take the stale path and equal ranks
are refused. Once an acked or nacked record leaves with no deferred newer version
waiting, its rank vanishes even while other keys stay queued, so late lower or equal
ranks enter.

On 2026-12-31 the maintainer ruled that "from the consumer's perspective, and this is all
consumers of a given queue, the ranks for a given key should be strictly monotonically
increasing", matching live publish behaviour after a key leaves; nacked records count,
and unsettled redeliveries stay allowed ("Strictly increasing then applies to each new
version of a key. Handing back the same unfinished record isn't a new version.").
Replaying a nacked payload (Decision 0038) needs a higher rank while remembered. The live
queue still determines order, `new_key` vs `superseded`, length, and membership. Simple
first, tighter later was noted (not a ruling); a limit setting keeps storage private.

## How far back, for how much memory

Bounded options count events, giving identical answers for identical events. The
maintainer's goal (seconds or minutes at least, days if possible) sizes `N` as a planning
estimate, never a clock promise.

Requested heap bytes per key promised at 1M keys (rising order), extrapolated to 1 GB at
16 B (fill time at first-time keys/s; reach at different keys leaving/s):

| Layout | 16 B | 64 B | 1,024 B | 1 GB holds | Reaches back at 10 a second | Reaches back at 1,000 a second |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Remember every key (`BTreeMap`) | 80 | 128 | 1,088 | 12.6M | ~14.5 days (fills) | ~3.5 hours (fills) |
| Two maps (peak) | 159 | 255 | 2,175 | 6.3M | ~7.3 days | ~1.7 hours |
| Oldest first — plainest | 145 | 193 | 1,153 | 6.9M | ~8.0 days | ~1.9 hours |
| Oldest first — linked | 107 | 155 | 1,115 | 9.4M | ~10.9 days | ~2.6 hours |
| Oldest first — compact | 56 | 104 | 1,064 | 17.7M | ~20.5 days | ~4.9 hours |
| Packed blocks, 10 closed (plain) | 39 | 97 | 1,249 | 25.7M | — | — |
| Packed blocks, 10 closed (128-bit) | 30 | 30 | 30 | 33.0M | — | — |

Compact 1 GB figures are linear estimates; packed-block reach is omitted (returning keys
shrink it). Other sizes, random order, latency, and `HashMap` churn:
[`benchmark.md`](./benchmark.md).

## What happens beyond `N`

Sameness, unlimited keys, and limited memory cannot all hold. Beyond `N`, a lower or
equal rank can enter silently if forgotten with no live record: nobody is told, publish
answers as a new key, and later publishes are judged against it.

Ruled out:

- **Cross-key rank comparisons** ("Ranks are not comparable between keys!"): floors,
  windows, shared slots, sketches, short fingerprints.
- **Wall clock for correctness** ("we should avoid using the wall clock for anything that
  concerns correctness"): timestamp refusals and, under our wider reading (not the
  maintainer's words), elapsed-time forgetting.
- **Presence-only filters:** cannot distinguish higher, equal, or lower ranks.

## The options

Judged by publish differences vs never forgetting on the same past (lower/equal admitted,
or good refused).

| Option | How far back it matches | Beyond that | Main cost |
| --- | --- | --- | --- |
| **Do nothing** | Live records only. | Late lower or equal ranks enter after leaving. | Zero bytes in queue. |
| **Remember every key** | Forever (atomic store, live checked first). | Never differs; grows forever on unique keys. | Unbounded memory. |
| **Oldest first** | Exact last `N` different keys. | Old ranks can enter; no good records refused. | 56–145 bytes (16-byte key); no whole-map drop. |
| **Two maps** | At least `N` (up to twice `N`). | Same as oldest first. | 159 B/key at peak (16 B); 34–44 ms standalone pause (1M 32-byte keys). |
| **Blocks** | Full `N` only if keys never return; down to one block. | Same as oldest first. | Ten closed maps; scans every map. |
| **Packed blocks** | Full `N` only if keys never return. | Same as oldest first. | 1.5–2.1 ms pack (100k); see table above. |
| **Stored hash** | Store reach minus collisions (ideal hash, independent keys; small daily chance ≈ new keys/day × keys remembered / `2^bits`; one billion keys remembered, 1,000 new keys/s: ~0.5% 64-bit, ~1 in `10^12` 96-bit, ~3 in `10^22` 128-bit). | Old ranks can enter beyond reach; collisions (no signal in ordinary queue answers) can refuse or shed good records, or let lower ones in. | 30 B packed or 40 B compact (128-bit), seeded hash, ruling 6 exception. |
| **Caller retires keys** | Until retired. | Missed retires leak; early ones can let old ranks in. | Retire call and safety cap. |
| **Guard outside** | Live; forever if consumers guard. | Queue hands out old ranks; consumers check and apply in one step. | Zero queue bytes; state in consumers. |

LRU, clock, and S3-FIFO forget by use, not leaving order, so cannot promise exact last
`N` (not measured).

**`record-queue` and `record-queue-py`:** Pure Rust, no effects or unsafe code;
`HashMap`, `HashSet`, `RandomState`, and `rand` are forbidden. `BTreeMap` options keep
history outside `records` (length/membership live-only). `record-queue-py.allium`
specifies `on_shed` on `stale`, not `EqualRank` (`_queue.py` at `a12b13c` lacks it). A
drained `RecordQueue` keeps an 808 B empty node (81 MB over 100k queues).

**`libpachinko` (100,000 pockets):** One shared limit, not 100,000 separate ones (a busy
pocket can shorten quiet ones). Remembering every key (32 B keys, 33 B prefix): 1
key/pocket is 13 MB shared vs 42 MB separate; 10 is 129 vs 71 B/key; 100 is 129 vs 98
(compact IDs are an option). Linked limit (1 key/pocket): 17 MB shared vs 54 MB separate;
plainest was not run with pockets. `docs/specs/pachinko.allium` reclaims `Discard`s then
`DeadLetter`s without placing remembered ranks.

**Restarts:** Every in-queue option starts empty after restart, so an old rank from
before can enter silently; an outside guard still protects if it keeps its state across
the restart. A later write-ahead log restores records and history together; closed blocks
can be saved once.

## What others do

Kafka, Elasticsearch, NATS JetStream, and SQS FIFO expire what they remember by elapsed
time, which our wider reading of the clock ruling excludes. Cassandra TWCS and RocksDB
FIFO free closed files whole; etcd reports its compaction boundary on cancelled watches.
Sources: [`prior-art.md`](./prior-art.md).

## Decisions and open uncertainty

**Decisions for the maintainer, in order of weight:**

1. Step 1 alone for the MVP, or steps 1 and 2? Always on, or chosen per queue? (Our view:
   always on — a promise off by default protects nobody; from step 1, a publish equal to
   the live or remembered rank gets `EqualRank`.)
2. Limit (`N`): count or bytes, size, default? (Report keys held and forgotten, for
   information only.)
3. `libpachinko`: one shared limit, and where remembered ranks sit during reclamation?
4. Later: may a stored hash replace long keys? (A collision compares ranks of two keys,
   which the maintainer ruled out, so any width needs an exception; 128-bit odds above.)

**Facts that would change the answer:** new keys/s, how late records arrive, and whether
a 34 ms+ standstill matters. If keys do not return and arrive in rising order, short keys
favour two maps on average reach; long keys favour oldest first, then a stored hash.

**Still uncertain:** every stream was invented, nothing ran on real traffic, `libpachinko`
was read, not run. Next step: memory vs different answers on real traffic.

**Scope narrowed from ticket:** short table, prose, and `benchmark.md` (one restart note)
keep this under 2,000 words; hash collision odds were estimated, false refusals not
measured; benchmark uses `run_all.sh` in its own crate (no blocks-of-maps struct);
BullMQ, Oban, River, and CRDT tombstones not surveyed.
