# What it costs to remember the rank of a key that has left

This report is for engineers and agents who build the rank memory of `record-queue`
([T102][t102]), decide whether Pachinko needs one ([T101][t101]), or later add a limit to it. It
says what goes wrong without a rank memory, what remembering costs, and what each way of
forgetting loses.

**Answer:** One sorted map that remembers every key was the simplest layout tested. It requested 80
bytes of heap for each 16-byte key and 128 bytes for each 64-byte key. If a limit is needed later,
the researchers would forget the key that left longest ago. Their first choice for that took 145
bytes for each 16-byte key, and the tightest one took 56. All four figures were **measured** with
one million keys added in sorted order.

**Decided on 2026-12-31:** every record queue gets a rank memory, chosen when the queue is created.
The only one so far keeps every key, and a limit is deferred ([decision 0041][d0041]). The
specifications for [Rust][rq-spec] and [Python][py-spec] hold the exact rules. T102 builds them, and
nothing is built yet. Whether Pachinko also remembers ranks is still open.

## Terms and evidence

- A **rank** orders the versions of one key. A higher rank is a newer version.
- A **hold** is the time during which a consumer has the records that it pulled.
- A **key leaves the queue** when its acked or nacked record is removed at the end of a hold and no
  newer version is waiting.
- A **rank memory** holds the rank at which each key last left.
- A publish is compared with the newest version of its key in the queue. If the key has no record
  there, it is compared with the remembered rank, if any. A lower rank is **stale**, and the record
  queue gives the published record back. An **equal rank** is refused with an error.
- **`N`** is the number of keys that a limited rank memory is set up for.
- A **pocket** is a named queue entry in Pachinko that owns its records.
- **Heap** means the bytes that the program requested. In separate tests of the map that keeps
  every key, the process used about 6 to 12% more (**measured**).

Claims are marked **measured**, **read in source**, **estimated** (worked out from measured
figures) or **reported** (by users of other systems). All tests ran on one Apple M5 Pro laptop with
macOS and Rust 1.99.1, with generated keys and traffic. They used the record queue at commit
`a12b13c`, as ticket T97 left it. The test code is on a local branch and is not published.
[`benchmark.md`][benchmark] has the method, the layouts and all the figures.

## Key findings

- **Without a rank memory, the tested queue let old versions back in.** After a key had left, a
  lower or equal rank was accepted as a new key (**measured**).
- **Keeping every key fills 1 GB in 52 minutes to 14.5 days in these examples.** The first figure is
  for 1,000 new 256-byte keys a second, and the second is for 10 new 16-byte keys a second
  (**estimated**).
- **Any limit can let old versions back in.** The tested limits accepted an old version as new when
  its key was forgotten and had no record in the queue. They gave no warning.
- **Forgetting the oldest key first never frees a whole map at once.** The two-map layout does.
  Freeing a map of one million 32-byte keys in random order took 34 to 44 ms on its own
  (**measured**).
- **Packed blocks and stored hashes weaken the promise further.** Packed blocks can remember fewer
  keys when keys return. Stored hashes can mix up two keys (**measured**).

## Without a rank memory, an old version could follow a newer one

The tested queue compared a publish only with the records that it still had. To close the gap, save
a key's rank in the same step that removes its last record.

![What the record queue does when a departed key returns.](rank-forgotten.svg)

The maintainer ruled: "from the consumer's perspective, and this is all consumers of a given queue,
the ranks for a given key should be strictly monotonically increasing". Under that ruling:

- A nacked record counts as handed out. To replay it while its key is remembered, publish it at a
  higher rank ([decision 0038][d0038] covers replay).
- A record that was neither acked nor nacked can be handed out again at its own rank, because it is
  not a new version.

The [Pachinko specification][pachinko-spec] has the same gap (**read in source**). T101 asks the
maintainer whether to close it and, if so, how.

## Keeping every key is safe only while all the keys fit in memory

Before you rely on it, estimate how many different keys will leave between restarts.

![One map reaches 1 GB of requested heap in about 52 minutes to 14.5 days in these examples.](time-to-fill.svg)

The chart assumes a steady rate of keys that never left before, added in sorted order. In random
order, the map took less heap (**measured**). Section 4 of [`benchmark.md`][benchmark] has the times
for 4 GB and 16 GB.

## A limit weakens the promise, so it needs the maintainer's agreement

Fixed memory cannot hold exact ranks for an unlimited number of keys. This follows by counting,
whatever the layout. Anyone who adds a limit must therefore say what the queue still promises, and
what can happen to a forgotten key.

For example, suppose that a key left at rank 5, was forgotten, and has no record in the queue. A
publish at rank 3 is now accepted as new. If its departure is remembered, the memory holds rank 3,
although rank 5 was handed out before.

Two rulings narrow the choice:

- **"Ranks are not comparable between keys!"** Two keys may have the same rank, but the rank
  remembered for one must never decide a publish of the other. So the queue cannot use one lowest
  rank for all keys, or one stored entry for two keys.
- **"we should avoid using the wall clock for anything that concerns correctness"**. So the queue
  cannot refuse a publish by its timestamp. The researchers also took this to exclude "forget after
  an hour", but the maintainer did not say that.

The researchers therefore looked only at limits on the number of keys or bytes. Four points are easy
to miss:

- One hold can end with more than `N` keys leaving. A memory of exactly `N` keys then forgets some
  of them in the same step.
- A limit on keys limits bytes only if the length of a key is limited too.
- A limit in bytes must allow for the peak, which can be higher than the normal size.
- A memory inside the queue is empty after a restart, unless something restores it. This is also
  true of the map that keeps every key.

The maintainer's goal for late versions was "At min seconds/minutes. Ideally we would also handle
days or more". It helps to choose `N`, and it is not a promise about time.

## Only the oldest-first layouts remember exactly the last `N` keys

| Layout | How it works | What it remembers | Main drawback |
| --- | --- | --- | --- |
| Every key | One sorted map from key to rank | Every key that has left | It grows without a limit |
| Two maps | Keys go into the current map. At `N` keys it becomes the previous map, and the older map is freed. Lookups check the current map first | At least the last `N` keys. At its peak it has up to `2N` entries, and a key can be in both maps | The queue stops while a whole map is freed |
| Oldest first, plainest | One map sorted by key, and one by order of leaving | Exactly the last `N` keys | Two entries for each key take more heap than in the next two layouts |
| Oldest first, linked | One map sorted by key, and arrays that chain the keys in order of leaving | Exactly the last `N` keys | It needs more code than the plainest layout |
| Oldest first, compact | The same chain, with a hash index in place of the sorted map | Exactly the last `N` keys | It needs the most code, and some sets of keys can make lookups slow |
| Packed blocks | Keys collect in an open map. A full map is packed into a sorted block, and the oldest block is freed when there are too many | At least the last `N` keys if no key returns. Otherwise it can be as few as one block holds | A key that returns can take up space in several blocks |

When a key leaves again, the oldest-first layouts count it from its latest departure.

## The layouts took 30 to 159 bytes for each 16-byte key

![Requested heap for five rank-memory layouts.](memory-per-key.svg)

The two columns of bytes were **measured** with room for one million keys, added in sorted order.
The one exception is the 1,024-byte figure for stored hashes. It is **estimated** from the run with
16-byte keys, because a stored hash always has the same width. The other columns are **estimated**
from the figures for 16-byte keys.

| Layout | 16-byte key | 1,024-byte key | Keys in 1 GB | Reach at 10 keys a second | Reach at 1,000 keys a second |
| --- | ---: | ---: | ---: | ---: | ---: |
| Every key | 80 B | 1,088 B | 12.6M | 14.5 days | 3.5 hours |
| Two maps, at peak | 159 B | 2,175 B | 6.3M | 7.3 days | 1.7 hours |
| Oldest first, plainest | 145 B | 1,153 B | 6.9M | 8.0 days | 1.9 hours |
| Oldest first, linked | 107 B | 1,115 B | 9.4M | 10.9 days | 2.6 hours |
| Oldest first, compact | 56 B | 1,064 B | 17.7M | 20.5 days | 4.9 hours |
| Ten packed blocks, at peak | 39 B | 1,249 B | 25.7M | — | — |
| Ten packed blocks with 128-bit hashes, at peak | 30 B | 30 B | 33.0M | — | — |

**Reach** is how far back a layout remembers when different keys leave at that steady rate. For the
map that keeps every key, it is the time until the map needs more than 1 GB. For two maps, it covers
only the last `N` keys, which are guaranteed. Packed blocks have no figure, because their reach can
shrink when keys return.

## The researchers would start with the plainest oldest-first layout

This is the researchers' view and not a decision. The plainest layout needs the least code of the
three that remember exactly the last `N` keys. A tighter one can replace it later without changing
any answer, when `N` keys no longer fit in the memory available.

The tests also compared four layouts at about the same peak heap for ranks. The peaks were
estimated, and the targets were 256 KiB with 16-byte keys and 1 MiB with 256-byte keys. All the
traffic included late and equal ranks. The table shows how many of those got in for keys that had
left. A smaller share is better (**measured**, section 6 of [`benchmark.md`][benchmark]).

| Generated traffic | Two maps | Plainest | Linked | Compact |
| --- | ---: | ---: | ---: | ---: |
| 16-byte keys, main stream always picks new keys | 29.49% | 38.59% | 34.51% | 15.47% |
| 16-byte keys, main stream picks a busy key 80% of the time | 2.43% | 4.02% | 3.43% | 0.43% |
| 256-byte keys, main stream always picks new keys | 30.35% | 27.72% | 25.11% | 21.49% |
| 256-byte keys, main stream picks a busy key 80% of the time | 2.89% | 1.79% | 1.57% | 1.04% |

Use this table only to compare the layouts within a row. The percentages do not predict real
traffic, because the delays were invented. With 16-byte keys, the linked layout had about 7% more
heap than the target. No layout refused a good record.

- **Plainest** removes one key at a time. Ending a hold still takes longer when more keys leave.
- **Two maps** was the second choice. It needs less code, and it let in fewer old versions than the
  plainest layout with 16-byte keys. The pause counted against it. When ending a hold of 1,000 keys
  also freed a map of one million 16-byte keys, it took a median of 50.42 ms (**measured**).
- **Linked** takes less heap than the plainest layout at the same `N`, and it let in fewer old
  versions in all four tests. Some of the researchers preferred it to the compact layout, because it
  needs no hashing.
- **Compact** let in the fewest old versions in all four tests. But the record queue may not use random
  numbers, so its hashes are predictable, and some sets of keys can make lookups slow (**read in
  source**, not timed). It also reserves about 40 MB at once for one million keys (**measured**).

## Packed blocks can forget early, and stored hashes can mix up keys

- **Packed blocks:** ten blocks of 100 keys each remembered only 383 to 448 different keys. In that
  test, 100 busy keys were picked 80% of the time (**measured**).
- **Stored hashes:** a 128-bit hash in place of the key takes the same space for any length of key.
  But two keys with the same hash share one rank. In tests with forced collisions, good records were
  turned away and old ones were let in (**measured**). Using hashes alone would need an exception to
  the ruling on ranks of different keys. Assume an ideal hash, one billion remembered keys and 1,000
  new ones a second. The chance that a new key collides with a remembered one in a day is then about
  3 in `10^22` (**estimated**).

Moving the work out of the queue does not keep the promise either. If callers say when to forget a
key, an early call lets old versions in. If consumers check ranks themselves, the queue still hands
out old versions.

## One shared memory took less heap only when each pocket held few keys

If Pachinko gets a rank memory, T101 asks whether pockets share it. The tests modelled 100,000
pockets with 32-byte keys and maps that keep every key. The shared map had 65-byte keys, to allow
for a 33-byte pocket name in front of each key. The table shows the heap for the ranks alone
(**measured**, section 8 of [`benchmark.md`][benchmark]).

| Keys that left each pocket | One shared map | One map for each pocket |
| ---: | ---: | ---: |
| 1 | 12.86 MB | 42.40 MB |
| 10 | 128.62 MB | 71.20 MB |
| 100 | 1,286.19 MB | 976.80 MB |

One shared limit in bytes could bound the memory for all ranks, if it covers the peak. But a busy
pocket could then push out the ranks of a quiet one.

## Several other systems forget after a fixed time

Kafka, Elasticsearch, NATS JetStream and Amazon SQS FIFO forget by elapsed time (**read in
source** or in the vendor's documents). The researchers' reading of the clock ruling excludes that
here. [`prior-art.md`][prior] has the details, and the memory and clean-up problems that users
reported.

## Real traffic, Linux and Pachinko itself were never measured

Before you choose `N`, measure how many different keys leave each second and how late old versions
arrive. Multiply the two for a first estimate. Then check it against bursts, the largest hold and
the memory available.

- **The environment was narrow.** All traffic was generated, on one Mac. The Pachinko specification
  was read, and its code was not run.
- **Only some layouts ran with 100,000 pockets.** Two maps, the linked layout and packed blocks ran
  with 1, 10 and 100 keys in each pocket. The plainest and compact layouts did not run at that
  scale.
- **Nobody measured how often stored hashes give a wrong answer.** Only the chance of a collision
  was estimated.
- **The pause may not matter to you.** If keys are short and the pause is acceptable, two maps may
  suit you better than the plainest layout. The pause was 50.42 ms at the median in one test, and
  102 ms in a separate run.

[benchmark]: ./benchmark.md
[prior]: ./prior-art.md
[d0038]: ../../../docs/decisions/0038-shed-listing-and-new-pocket-first.md
[d0041]: ../../../docs/decisions/0041-record-queue-crate-and-python-bindings.md
[t101]: ../../tickets/T101-pachinko-rank-memory-spec.md
[t102]: ../../tickets/T102-record-queue-rank-memory.md
[rq-spec]: ../../../crates/record-queue/specs/record-queue.allium
[py-spec]: ../../../crates/record-queue-py/specs/record-queue-py.allium
[pachinko-spec]: ../../../docs/specs/pachinko.allium
