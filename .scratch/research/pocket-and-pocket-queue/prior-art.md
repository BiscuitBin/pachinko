# Prior art: how other systems share a facility between many units

The maintainer paused the rulings on 2027-01-01 and asked how other systems lay out such facilities, why,
and whether they would do it again. This page is the evidence behind questions 1, 2, 3, 7 and 9 of the
[report](README.md).

**Answer:** the evidence is mixed, and none of it measures our case. Iggy and Kafka remember producers in
each partition, as each pocket remembers its ranks, and in Kafka their growth is a known trouble. That is a
caution wherever the ranks are kept. Redis and TigerBeetle lend a facility for each call, while DataFusion
and Kafka keep handles. For a count of expiries outside the pocket, Kafka and NATS do it, while Redis moved
expiry into the object. Two details of the design came from here: a pocket can say how many keys it
remembers, and the count of lease expiries sits on the lease itself while there is one.

The systems were read before ruling 9 changed, and partly to test its first answer, one store that is lent
for each call.

## How far to trust it

- Nine systems were read at their latest release. A second reader checked the claims about code against
  the released source and narrowed many of them. This page uses only what was left, and the quotations
  were compared with their sources again.
- **None of these systems has 100,000 small units under one owner.** Most have many threads, disks or
  several machines. Nothing here measures our case.
- The columns "For Pachinko" and "Fits when" are our inference, not the authors' view and not measured.
- Nothing was built or run.

## Three ways to reach a shared facility

| Way | Who does it | Source | Fits when |
| --- | --- | --- | --- |
| Each unit keeps a handle | DataFusion: a reservation holds the shared pool, and gives its memory back when it is dropped | `datafusion/execution/src/memory_pool/mod.rs:335-361`, `512-516` | There are few, large users |
| | Kafka: each in-flight batch keeps the timer, the clock and the timeout handler | `server/src/main/java/org/apache/kafka/server/share/fetch/InFlightBatch.java:60-78` | As above |
| It is lent for each call | Redis: a callback table for expiry buckets is an argument of each call, "to save memory" | `src/ebuckets.h:182-186` | There is one owner and many small units, as here. It was the first ruling on question 9 |
| | TigerBeetle: a manifest level is given the node pool when it inserts a table. Other structures there keep handles | `src/lsm/manifest_level.zig:208-212` | As above |
| | Iggy: a check of capacity borrows the table of stored offsets | `core/partitions/src/consumer_offset_capacity.rs:278-283` | As above |
| **Each unit has its own (ruled, question 9)** | Iggy: each partition has a table of producers, with a limit of its own. It drops the longest idle | `core/partitions/src/iggy_partition.rs:150`, `core/partitions/src/producer_state.rs:40`, `230-244` | Each unit can look after its own memory. A limit over all units needs something more |
| | Kafka: each partition's log has its own producer state | `storage/src/main/java/org/apache/kafka/storage/internals/log/UnifiedLog.java:130` | As above |

## What they gave up, and why

| System | What it was | What went wrong, in their words | For Pachinko |
| --- | --- | --- | --- |
| DataFusion, 2022 | A memory manager that also told its users when to act | "It also mixes the concept of limiting memory, with "memory scheduling" where it tries to distribute memory "fairly"." [1] Its waiting could block the worker threads [2] | A caution if memory pressure is put on pockets later. A reviewer liked "moving `spill()` out of memory management" [1]. Now an operator whose request fails has to free memory itself, or end with an error |
| Iggy, 2026 | State that all cores share, copied to each core behind `RefCell` borrows | "Turns out that holding a RefCell borrow across an .await point can cause runtime borrow panics" [3] A version with borrows for memory only failed too, with background tasks. They gave it up for the shared state, and still use `RefCell` elsewhere (`core/partitions/src/consumer_offset_capacity.rs:35-37`) | **Weak support for a lent store.** A call on a pocket has no `.await`, so this fault would not occur in it |
| Kafka, still open | Each partition remembers its producers until they expire by age. One with an open transaction does not expire, and retention can remove one sooner (`transaction-coordinator/src/main/java/org/apache/kafka/coordinator/transaction/TransactionLogConfig.java:58-59`) | "the broker is still exposed to OOM if it has high number of PID before" the expiry time [4]. Dropping old ones above a limit was rejected: "This solution will risk the idempotency guarantees" [4] | **A caution for every layout of question 9.** Remembered ranks grow in the same way, wherever they are kept. So a pocket can say how many it has. Today none is removed for capacity, and to forget one would weaken our promise |
| Redis, 2025 | Expiry times in a second table, at about 40 bytes for each item [5] | The old table cost memory. Key, value and time in one object use "25-37%" less for short strings. The new design did not bring the hoped-for speed, which is "offset by additional maintenance overhead" in it [6] | **Against a separate table of expiry counts.** So the count is on the lease, and the table holds only pockets that wait after a lapse |
| DuckDB, 2026 | Each sort booked memory when it was made | Idle sorts held memory that a working one needed. Now "Idle hash groups, and groups that skip sorting, book nothing." [7] | An idle pocket should cost the other parts nothing |

What they kept: TigerBeetle sizes all memory at the start, because "static allocation is a forcing function
to ensure that everything has a limit" (`docs/ARCHITECTURE.md:221`). That does not fit here as it is: a
publish is never refused for capacity.

## What it says about the questions

| Question | For the ruling | Against it, or unclear |
| --- | --- | --- |
| 1. Expiry count with the leases | Kafka keeps the delivery count beside the lock's owner and timer (`server/src/main/java/org/apache/kafka/server/share/fetch/InFlightState.java:41-53`). NATS keeps pending deliveries and their counts with the consumer (`server/consumer.go:491-496`) | Redis moved expiry into the object [6] |
| 2. Work the state out | Valkey 9.2 fixed "expired hash fields left untracked after listpack-to-hashtable conversion, which could crash the server on a later write" (`00-RELEASENOTES:216`). Our reading: a fact that is recorded twice can fall out of step | The note does not name a second record as the cause, and it concerns hash fields, not whole keys |
| 3. Keep, move or park | Kafka gives a batch its new state when a lock times out, and not the reason (`core/src/main/java/kafka/server/share/SharePartition.java:3046-3056`) | TigerBeetle returns the reason of an eviction, but to a client (`CHANGELOG.md:323-326`) |
| 5. Seeing a parked pocket | DataFusion "spent time chasing OOMs in the wrong place" until its errors named the largest users [8] | It is about errors, not about units that wait. The question stays open |
| 7. No trait yet | DataFusion made its manager a trait when people wanted different policies [9] | NATS has two real stores behind one interface (`server/store.go:95`). No system settles it |
| 9. Each pocket keeps its own ranks | Iggy and Kafka remember producers in each partition. For one of the maintainer's reasons, that each pocket decides how it uses less memory, DataFusion is an analogy and no more: an operator whose request fails "must either first free memory (e.g. by spilling to local disk) and try again, or error" (`datafusion/execution/src/memory_pool/mod.rs:70-72`) | DataFusion differs in two ways. A pool counts what its operators reserve, and plans can share one. And an operator acts when its request is refused, while Pachinko refuses no publish for capacity, and the direction for later starts with pockets out of line and not with a request. Kafka's remembered producers can fill a broker's memory [4], a caution for every layout. Iggy's limit forgets producers, and to forget a rank would weaken our promise. Redis and TigerBeetle lend |

Nothing was found that bears on questions 3b, 6 and 8. For question 4, Redis keeps an index beside the
truth, as the pocket queue does, and has to keep it in step on each change (`src/db.c:2931-2953`).

**Not found:** why the authors of NATS chose their layout, and any system that limits remembered keys
without weakening its promise.

## Sources

Paths above are in the released source:

| System | Release | Commit |
| --- | --- | --- |
| DataFusion | `56.1.0` | `f473f56d` |
| DuckDB | `v2.0.1` | `8d78114e` |
| RocksDB (read, nothing used here) | `v11.14.0` | `3f56cbf4` |
| Iggy | `server-0.10.0` | `91e02063` |
| Kafka | `4.4.0` | `1156b275` |
| NATS Server | `v2.15.4` | `0045630c` |
| Redis | `8.12.2` | `048c952b` |
| Valkey | `9.2.2` | `c9494773` |
| TigerBeetle | `0.18.2` | `45b27bac` |

Pages, read on 2027-01-01:

1. tustvold, 2022-12-05: <https://github.com/apache/datafusion/pull/4522>
2. tustvold, 2022-11-22: <https://github.com/apache/datafusion/issues/4325>
3. Grzegorz Koszyk, 2026-02-27: <https://iggy.apache.org/blogs/2026/02/27/thread-per-core-io_uring/>
4. Omnia Ibrahim and Claude Warren, a proposal under discussion, updated 2024-06-13:
   <https://cwiki.apache.org/confluence/display/KAFKA/KIP-936%3A+Throttle+number+of+active+PIDs>
5. moticless, 2024-03-26: <https://github.com/redis/redis/issues/13172>
6. moticless, 2025-02-16, with results of 2025-03-10: <https://github.com/redis/redis/pull/13806>
7. anhphanmd, 2026-11-20: <https://github.com/duckdb/duckdb/pull/29131>
8. wiedld, 2024-07-26: <https://github.com/apache/datafusion/pull/11665>
9. alamb, 2022-12-06, in the discussion of page 1
