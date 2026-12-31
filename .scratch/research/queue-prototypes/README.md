# What the queue prototypes showed

This report is for engineers and agents building the new `pachinko` queue after the
[clean-slate reset][d0037]. Four prototypes were built and closed or deleted. This report answers
what they showed about storing records, running the queue, and putting it on the wire.

A **pocket** is a named queue entry that owns its records. A **lease** is a consumer's exclusive,
renewable claim on one pocket. A **tick** ends overdue leases and removes expired shed records. An
**ack** marks a held record processed while keeping it held until lease end. The **median** is the
50th percentile. The **99th percentile** marks the slow tail.

**Answer:** The prototypes favour keeping pulls and lease ends off whole pockets, freeing storage
when pockets empty, and delaying held-payload copies. [Decision 0019][d0019] already chooses one
owner task, a separate tick channel, and HTTP with JSON. The reset kept those decisions and
removed the implementation.

## Key findings

- **Keep pulls and lease ends off whole pockets** (**measured**). Deep pockets slowed the October
  prototypes 16 to 79 times, while the compact log held its rate.
- **Free storage when a pocket empties** (**measured**). Emptied map and Arrow pockets kept about
  1.7 KiB of heap, while the compact log dropped to 137 bytes.
- **Delay held-payload copies** (**measured**). Copying late cut one-kilobyte settle time by 64.4%
  and slowed the old defer path by 89.8%.
- **The owner task gave higher throughput at 64 clients, with mixed latency** (**measured**). It
  gave higher throughput than both mutexes across worker counts, while both mutexes kept lower
  medians.
- **Quiet HTTP led single publishes on loopback, while map-backed Flight led batches**
  (**measured**). Shipped HTTP reached 99,161 single publishes/s against 76,058 for shipped
  Flight.
- **Stopping with about 45 million rows took over ten seconds** (**reported**). Reviewers
  attributed the delay after `SIGINT` to releasing queue state.

## Prototypes and evidence limits

| Prototype | Source | Store | Execution and wire |
| --- | --- | --- | --- |
| Worker pool | [Pull request 36][pr36] | Inline maps | Order thread and workers, no wire |
| Flight service | [Pull request 38][pr38] | Arrow and map | One owner task, Flight (gRPC) |
| HTTP service | [Pull request 39][pr39] | Inline B-tree map | Global mutex, HTTP/1.1 JSON |
| Compact log | [Pull request 56][pr56] | Chunked-arena log | Flight owner and wire |

All comparisons ran on one Apple M5 Pro laptop on mains power using macOS and Rust 1.99.1. Clients
and service shared that laptop, and clients waited for each reply before sending the next. These
figures describe local macOS runs against deleted code, never Linux.

The October worker sweep, 2 November probe, [pull request 40][pr40] tests, and November comparison
were separate runs and carry their dates below. In November, all 76 historical scenarios passed on
the map, Arrow, and compact-log stores under the older 190-obligation specification.

## Deep pockets expose whole-pocket pull and release work

Limit how much of a pocket each pull or lease end inspects.

![The compact log held its consume rate in deep pockets.](deep-pocket-collapse.svg)

The October prototypes slowed sharply when the same records were concentrated into ten pockets
(**measured**). Source inspection found whole-pocket sorting, scanning, copying, or batch
rebuilding in every slow backend (**read in source**).

In November, the compact log held its consume rate in deep pockets (**measured**). With many
shallow pockets, it processed 1.50 million records/s against 2.07 million for its branch's map
(**measured**, unprofiled). [Decision 0020][d0020] specifies when held records leave the held set.

## Emptied pockets keep heap unless inner state is dropped

Free a pocket's internal allocations when it empties, because pockets are never deleted.

![The compact log retained less heap after pockets emptied.](store-memory-footprint.svg)

Fresh empty maps used zero store heap, and retained heap appeared only after use (**measured**).
On 2 November, the probe published, pulled, acknowledged, and released one record in each of
10,000 pockets. The compact log dropped each emptied pocket's boxed state and kept an 8-byte
inline slot. Whole-queue numbers include queue allocations and cover only the three tested stores.

## Delaying held-payload copies sped up pull and settle

Copy a held payload only when a newer publish replaces it. Under [decision 0020][d0020], an ack no
longer triggers the old defer path. In November, delaying copies cut one-kilobyte settle time from 362.3 to 128.9 ns
(**measured**). The old defer path slowed by 89.8% at that size because unsuperseded keys copied
instead of moving (**measured**, **read in source**).

## The three stores trade speed, memory, and code size

Each store has a different strength. The map led publishing and mixed work with 1,000 pockets. The
compact log led in deep pockets and used the least memory. [Decision 0019][d0019] already rejects
Arrow storage.

| Metric (3 November 2026) | Map store | Arrow store | Compact log |
| --- | ---: | ---: | ---: |
| In-process publish, 1,000 pockets, 64 B | 4.89M rec/s | 351k rec/s | 3.72M rec/s |
| In-process consume, 10 deep pockets | 157k rec/s | 16k rec/s | 3.20M rec/s |
| In-process mixed workload, 1,000 pockets | 2.83M rec/s | 334k rec/s | 1.96M rec/s |
| Flight batch publish, 8 clients, 256 rows | 1.65M rows/s | 123k rows/s | 1.95M rows/s |
| Peak memory during consume, 1M preload | 423 MiB | 999 MiB | 215 MiB |

- **Ordinary network calls matched closely.** In November, the compact log and map stayed within
  2.5% on ordinary 64-byte Flight runs (**measured**). On one-kilobyte batches, the log fell to
  0.98 million rows/s against 1.53 million, with overlapping ranges.
- **Large batches raised tail latency.** In the largest batch run, the compact log's slow tail
  reached 116.3 to 118.7 ms (**measured**). The map store stayed between 37.9 and 47.2 ms.
- **Churn and defer missed the compact log's targets.** The November store run missed its defer
  speed target and exceeded Arrow's heap by 1,531 bytes under churn (**measured**). An earlier
  diagnostic traced the extra heap to hash-table growth.
- **Compact arenas cost code size.** The compact log needed 1,005 production code lines, or 2,803
  lines with inline tests (**read in source**).

## One owner task gave higher throughput at 64 clients; partitioning failed

Run the queue in one owner task with a separate tick channel ([decision 0019][d0019]).

![At 64 clients, the owner published faster than the yielding mutex.](execution-models.svg)

The owner task gave the highest median throughput at 64 clients across all tested worker counts
(**measured**). In that October run without HTTP, it published 3.1 times as fast as the yielding
mutex at 18 workers. It also published 1.7 times as fast as the plain mutex and led on consume.

Latency favoured different models depending on the percentile and worker count (**measured**).
Both mutexes kept much lower medians everywhere, while the owner had the lower slow tail with 18
workers. With four or six workers on consume, both mutexes had lower 99th-percentile latency than the
owner.

A single client pays a small channel hop to reach the owner task (**measured**). With one client,
the owner's median call took 334 ns against 208 ns for a direct call.

**Expiry-tick queueing:** Expiry ticks need their own channel so heavy batch traffic does not
queue ahead of them. In November, heavy Arrow batches delayed expiry confirmation to a median of
2,411 ms against 439 ms for the map (**measured**). Those figures are upper bounds because the
status probe waited in the same queue, and [decision 0019][d0019] gives ticks a separate channel
polled first. The separate service-runtime research report covers this probe in full.

**Partitioned workers:** Splitting the queue across worker threads failed to scale pulls and broke
pocket order ([pull request 36][pr36]). With 256 pockets and 36 clients, six workers raised
publishing in both sweeps (**measured**). Pulls rose in one sweep and fell in the other. By
stepping the machines, reviewers **reproduced** false empty pulls after a publish or release, and
claims that skipped a lapsed front pocket. [Decision 0023][d0023] keeps one global pocket order.

## Quiet HTTP led single publishes; map-backed Flight led batches

Batch publishes, and count the round trips when consuming.

![Quiet HTTP led single publishes, and map-backed Flight led batch publishes.](wire-and-logging.svg)

On loopback, the quiet HTTP variant doubled the map-backed Flight variant on single publishes,
while shipped builds were closer (**measured**). Capping HTTP logs at warn skipped both formatting
and writes, whereas shipped HTTP wrote about 150 MB during the untimed preload. Current
[configuration][cfg] defaults to info logging and records individual requests only at debug level.

Overlapping acks in Flight raised eight-client map-backed consume from 52.1k to 95.4k records/s
(**measured**). All three 64-client pipelined runs exhausted the one-million-record preload, and
concurrent HTTP acks were never tested.

[Pull request 39][pr39] published one record per request, so HTTP batch throughput came later from
[pull request 40][pr40]. That service **reported** 904,824 rows/s in eight-client batches and
870,269 rows/s with a raised batch limit. The [HTTP API][httpapi] defines batch publishing with a
1,000-row default, and [decision 0019][d0019] revisits Flight only for columnar publishers.

## The discarded service took over ten seconds to stop with about 45 million rows

In [pull request 40][pr40], reviewers **reported** over ten seconds from `SIGINT` to exit with
about 45 million rows, blaming queue-state release. The five-run test reached about 9.1 GiB of
resident memory with 47.3 million rows stored. The [HTTP API shutdown section][shutdown] sets the
current stop bound. The [storage report][storage] records ten-second memory readings.

## What was never measured

- **Linux, separate hosts, and open-loop load remain unmeasured.** Every run used one Mac with
  clients waiting for each reply before sending the next.
- **HTTP ack concurrency and a matched batch sweep remain unmeasured.** Neither concurrent HTTP
  acks nor a matched HTTP-and-Flight batch sweep was run.
- **Larger network loads remain unmeasured.** Network tests stopped at 64 clients, while the
  worker pool tested 144 clients in process. Deep pockets, shed backlogs, supersedes, and expiry
  at scale were not tested over the network.
- **Large-payload Flight batches gave no throughput figure.** The load generator rejected
  multi-result streams for 16 and 64 KiB batches in four October and six November cases.
- **Live suspend and durable recovery remain separate work.** [Decision 0026][d0026], loopback
  defaults, and empty restarts are specified, but the clock has not been validated under live
  suspend.

## The crate audit explains the compact log's memory cost

No tested crate met the compact log's memory limit, which was based on Arrow (**measured**). An
`IndexMap` sketch used 183 bytes per record on small payloads against 76 bytes for Arrow. It
had no shrink step, so a drained store kept 48.6 times the heap of a fresh one. Reviewers estimated
that a finished version would still save about 830 production code lines (**reported**).
[Decision 0041][d0041] specifies a standard-library-only Rust record queue.

[pr36]: https://github.com/BiscuitBin/pachinko/pull/36
[pr38]: https://github.com/BiscuitBin/pachinko/pull/38
[pr39]: https://github.com/BiscuitBin/pachinko/pull/39
[pr40]: https://github.com/BiscuitBin/pachinko/pull/40
[pr56]: https://github.com/BiscuitBin/pachinko/pull/56
[d0019]: ../../../docs/decisions/0019-service-runtime-tokio-and-http.md
[d0020]: ../../../docs/decisions/0020-held-set-until-lease-ends.md
[d0023]: ../../../docs/decisions/0023-pocket-order.md
[d0026]: ../../../docs/decisions/0026-clock-model.md
[d0037]: ../../../docs/decisions/0037-clean-slate.md
[d0041]: ../../../docs/decisions/0041-record-queue-crate-and-python-bindings.md
[cfg]: ../../../docs/reference/configuration.md
[httpapi]: ../../../docs/reference/http-api.md
[shutdown]: ../../../docs/reference/http-api.md#shutdown
[storage]: ../storage-durability/options-and-gcp-costs.md
