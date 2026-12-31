# Keeping ranks strictly increasing after a key's record leaves

How `record-queue` (with `record-queue-py`) and `libpachinko` keep ranks strictly
increasing across newly provided versions after a record leaves, in bounded memory.
Sources: [`prior-art.md`](./prior-art.md); layouts, seeds, and figures:
[`benchmark.md`](./benchmark.md) (saved on the local branch
`spike/t100-highest-rank-bench`).

## Recommendations (researchers' view — nothing is decided)

**One promise for both answers.** The goal is strictly increasing ranks across newly
provided versions of each key. To enforce it in bounded memory, the queue remembers the
rank recorded when each of at least the last `N` different keys most recently left,
counting each by its latest departure. Once a forgotten key lets an old record back in,
the rank kept is the last one handed out, not the highest ever. For a remembered key,
shed a lower rank as stale with its payload and refuse an equal rank, as while queued.
Use no clock and never compare ranks across keys. State "at least `N`" from day one, so
that a limit can come later without breaking a promise.

### What to build first, in two steps

1. **Remember every key.** One sorted map (`BTreeMap`) from key to rank. Five rules
   change per specification; no new call, setting, or answer kind. It matches a
   never-forgetting queue (when removal and storage happen together and publish checks
   live state first) and stays in tests as the reference. Safe alone only while all keys
   between restarts fit in memory: at 16-byte keys, 1 GB fills in ~14.5 days at 10
   first-time keys/s, or 3.5 hours at 1,000/s.
2. **Add the limit: "recent keys, oldest first", plainest form.** A second sorted map
   holds leaving order; past `N`, the oldest goes. It keeps the exact last `N` different
   keys with no whole-map drop during ordinary eviction (batches still scale with size).
   One million rising-order keys take 145 MB (16-byte) or 193 MB (64-byte): ~28 hours at
   10 different keys leaving/s, 17 minutes at 1,000/s, or 10 seconds at 100,000/s. Build
   before the first long-running service. Counting keys bounds bytes only if key length
   is bounded too. To retain every distinct key removed by one hold end, `N` must be at
   least that batch size (neither specification caps held-set size).

**Runner-up: two maps.** Shorter (42 lines against 64). At approximately equal estimated
history peaks on the two mostly-new invented streams (of four in
[`benchmark.md`](./benchmark.md)), it let in fewer lower and equal ranks for keys that
left at 16 bytes (29.5% vs 38.6%; at 256 bytes, 30.3% vs 27.7%). Rejected because
dropping the older map stops the queue: 34–44 ms for one million random-order 32-byte
keys (50 ms median in a 16-byte hold end), growing with `N`.

### Best design on its merits

**Recent keys, oldest first, exact `N`, with a compact index.** 56 bytes (16-byte keys)
and 104 (64-byte). At approximately equal estimated history peaks it differed least
across those four streams. At cap 2,000 it matched the plainest form's publish answers,
pulls, and retained counts across 170,595 returning-key steps; it kept exactly the last
`N` keys in every test, so it can replace the plainest form later. Two gaps remain: its
custom hash table uses an explicitly fixed seed (colliding keys can slow lookups to
linear time; randomness is forbidden by `record-queue`), and it preallocates index and
entry arrays (~40 MB empty at 1M keys; key payloads allocate on arrival).

**Dissent among the researchers:** oldest first with a linked order over a sorted map
(107 and 155 bytes) is better — no hashing, nothing to solve, safe step between.

**When to move on:** when `N` times bytes per key exceeds your budget. At 1,000 different
16-byte keys leaving/s, one day (86.4M keys) requests 12.5 GB plainest, 9.2 GB linked, or
4.9 GB compact (observed sorted-map RSS was 6–12% higher).

**Only if memory becomes the problem:** packed blocks (39 bytes) lose keys when keys
return. A stored 128-bit hash helps long keys at the price of rare wrong answers.

## What goes wrong today

While a key is live (commit `a12b13c`), lower ranks are shed as stale with payload and
equal ranks refused. Once an acked or nacked record is removed with no deferred newer
version waiting, its rank vanishes even while other keys stay queued, so late lower or
equal ranks enter.

On 2026-12-31 the maintainer ruled that "from the consumer's perspective, and this is all
consumers of a given queue, the ranks for a given key should be strictly monotonically
increasing", with the same result whether queued or gone. Nacked records count as
provided. Unsettled redeliveries stay allowed ("Strictly increasing then applies to each
new version of a key. Handing back the same unfinished record isn't a new version.").
Under this rule, replaying a nacked payload (Decision 0038) needs a higher rank while
that departure is remembered. Effects shared with a never-forgetting queue (order,
`new_key` vs `superseded`, length, membership) are not costs of forgetting.

The maintainer noted they may prefer a simple first version and tighter storage later
(not a ruling). Naming the setting as a limit keeps storage private.

## How far back, for how much memory

Bounded options count queue events so the same events give the same answers. The
maintainer's lateness goal ("At min seconds/minutes. Ideally we would also handle days or
more, but we will need to consider trade offs.") is a planning estimate to size `N`, not
a clock promise.

Requested heap bytes per key promised at one million keys (rising order), extrapolated to
1 GB for 16-byte keys (fill time at first-time keys/s for remember-every-key; reach at
different keys leaving/s for bounded layouts):

| Layout | 16 B | 64 B | 256 B | 1,024 B | 1 GB holds | Reaches back at 10 a second | Reaches back at 1,000 a second |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Remember every key (`BTreeMap`) | 80 | 128 | 320 | 1,088 | 12.6M | ~14.5 days (fills) | ~3.5 hours (fills) |
| Two maps (peak) | 159 | 255 | 639 | 2,175 | 6.3M | ~7.3 days | ~1.7 hours |
| Oldest first — plainest | 145 | 193 | 385 | 1,153 | 6.9M | ~8.0 days | ~1.9 hours |
| Oldest first — linked | 107 | 155 | 347 | 1,115 | 9.4M | ~10.9 days | ~2.6 hours |
| Oldest first — compact | 56 | 104 | 296 | 1,064 | 17.7M | ~20.5 days | ~4.9 hours |
| Packed blocks, 10 closed (plain) | 39 | 97 | 327 | 1,249 | 25.7M | — | — |
| Packed blocks, 10 closed (128-bit) | 30 | 30 | 30 | 30 | 33.0M | — | — |

Packed-block reach is omitted because returning keys shrink it. Random-order, latency,
hold-end, and `HashMap` churn figures sit in [`benchmark.md`](./benchmark.md).

## What happens beyond `N`

Perfect sameness, unlimited keys, and limited memory cannot all hold. Beyond `N`, a lower
or equal rank can enter silently if the key was forgotten and has no live record — nobody
is told, the publish answers as for a new key, and later publishes are judged against it.

Ruled out:

- **Cross-key rank comparisons** ("Ranks are not comparable between keys!"): floors,
  rank windows, shared slots, sketches, and short fingerprints.
- **Wall clock for correctness** ("we should avoid using the wall clock for anything that
  concerns correctness"): timestamp refusals and, under our wider reading (not the
  maintainer's words), elapsed-time forgetting.
- **Presence-only filters:** seeing a key cannot distinguish higher, equal, or lower
  ranks.

## The options

Judged by publish differences against a never-forgetting queue on the same past (lower or
equal admitted, or good record refused).

| Option | How far back it matches | Beyond that | Main cost |
| --- | --- | --- | --- |
| **Do nothing** | Live records only. | Late lower or equal ranks enter after leaving. | Zero bytes in queue. |
| **Remember every key** | Forever (atomic store, live checked first). | Never differs; grows forever on unique keys. | Unbounded memory. |
| **Oldest first** | Exact last `N` different keys. | Old ranks can enter; no good records refused. | 56–145 bytes (16-byte key); no whole-map drop. |
| **Two maps** | At least `N` (up to twice `N`). | Same as oldest first. | 159 bytes per 16-byte key at its peak; 34–44 ms pause (1M 32-byte keys). |
| **Blocks** | Full `N` only if keys never return; down to one block otherwise. | Same as oldest first. | 89 bytes (16-byte key, ten closed maps); scans every map. |
| **Packed blocks** | Full `N` only if keys never return (383 of 1,000 in a test). | Same as oldest first. | 39 bytes (16-byte key), 1,249 (1,024-byte); 1.5–2.1 ms to pack 100,000 keys. |
| **Stored hash** | Same reach as its store, minus collisions (ideal hash, independent keys, 1B at 1,000/s, per day: 0.5% 64-bit, 1 in `10^12` 96-bit, 3 in `10^22` 128-bit). | Old ranks can enter beyond reach; collisions can refuse or shed good records, or let lower ones in. | 30 bytes packed or 40 compact (128-bit), plus seeded hashing. |
| **Caller retires keys** | Until the caller retires each key. | Missed retires leak; early retires can let old ranks in. | Public retire call and a safety cap. |
| **Guard outside** | Live records; forever if consumers guard effects. | Queue hands out old ranks; consumers check and apply in one step. | Zero bytes in queue; moves state to consumers. |

**`record-queue` and `record-queue-py`:** Pure Rust, no effects or unsafe code;
`HashMap`, `HashSet`, `RandomState`, and `rand` are forbidden. `BTreeMap` options use
allowed structures and keep history outside `records`, leaving length and membership for
live records. `record-queue-py.allium` specifies `on_shed` on `stale` (not `EqualRank`);
`_queue.py` at `a12b13c` lacks it. A drained `RecordQueue` keeps an 808-byte empty
`BTreeMap` node (81 MB across 100,000 queues).

**`libpachinko` (100,000 pockets):** One shared limit for the deployment, not 100,000
separate limits; a busy pocket can shorten memory for quiet ones. With 32-byte keys and a
33-byte pocket prefix: 1 key/pocket takes 13 MB shared vs 42 MB separate; 10 take 129 vs
71 bytes/key; 100 take 129 vs 98 (compact pocket IDs are an option).
`docs/specs/pachinko.allium` reclaims `Discard`s then `DeadLetter`s without placing
remembered ranks.

**Restarts:** With every in-queue option, a restart starts with empty history, so an old
rank sent before it can enter silently afterwards; a later write-ahead log must restore
records and history together.

## What others do

Kafka drops idle producer IDs after one day by default unless a transaction is open (no
count limit in code). Elasticsearch ignores deleted-document versions after 60 seconds,
pruning during other work. NATS JetStream holds message IDs for two minutes by default
(no count limit in code). Amazon SQS FIFO drops repeated message IDs for five minutes.
Cassandra and RocksDB free closed files whole; etcd reports its compaction boundary on
cancelled watches. Sources: [`prior-art.md`](./prior-art.md).

## Decisions and open uncertainty

**Decisions for the maintainer, in order of weight:**

1. Step 1 alone for the MVP, or steps 1 and 2?
2. Limit (`N`): count or bytes, size, default? (Report keys held and forgotten, for
   information only.)
3. In `libpachinko`: one shared limit, and where remembered ranks sit during reclamation?
4. Later: may a stored 128-bit hash replace long keys?

**Facts that would change the answer:** new keys/s, how late records arrive, and whether
a 34 ms+ standstill matters. Without returning keys in rising order, short keys favour
two maps on average reach; long keys favour oldest first, then a stored hash.

**Still uncertain:** every stream was invented, nothing ran on real traffic, and
`libpachinko` was read, not run. Next best step: memory against different answers on real
publishes.
