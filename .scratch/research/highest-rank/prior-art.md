# Prior art: remembering keys after they leave

This page collects the external documents, source files, and issue reports behind the prior-art
summary in [`README.md`](./README.md). It shows how comparable queues, databases, stream engines,
and storage libraries retain per-key state after consumption or deletion, bound its memory, and
fail at a limit. Start with the lessons table for the main takeaways, then use the primary-sources
table to check exact versions, links, and line numbers.

No surveyed system was installed or run, except Rust's own `HashMap`, which was measured (see
[`benchmark.md`](./benchmark.md)). Every row comes from a primary document, source file, or
official issue tracker opened whole-page on 2026-12-31. In the Grade column, `second reader` means
a second reader independently re-read a separate fetch and upheld the note, `source read` means
the note rests directly on source code, and `one reader` means an unchecked single fetch. Every
row below holds `second reader`, and released behaviour, open proposals, and unconfirmed user
reports are stated apart.

## Lessons for retaining highest ranks

| Pattern | Systems | Lesson |
| --- | --- | --- |
| Time window, no count cap | Kafka producer state, Elasticsearch `index.gc_deletes`, NATS `duplicate_window` | Can grow without a count limit in a burst and still forget too soon for late records. |
| Fixed short window | Amazon SQS FIFO | Simple 5-minute limit stated up front, but checks IDs only (no version order). |
| Horizon and hard quota | etcd MVCC compaction | Telling callers *that* history compacted (`read`) differs from *where* (`watch` `CompactRevision`); quota blocks writes, keeps reads and deletes. |
| Per-key TTL vs. blocks | Flink TTL, Elasticsearch `LiveVersionMap`, Cassandra TWCS, RocksDB FIFO | Per-key TTL adds a timestamp and cleanup load (51 busy write threads reported); closed immutable blocks can be freed whole in O(1) (our inference). |
| Compact blocks and filters | Rust `hashbrown` / `BTreeMap`, LevelDB & RocksDB `BlockBuilder`, Ribbon filters | Churning `HashMap` doubles from deleted slots; sorted immutable blocks carry zero hash-table slack (our inference) and compress shared prefixes; Ribbon filters save ~30% for presence only, no rank. |
| Restart behaviour | Elasticsearch `#101178`, NATS `rebuildDedupe()`, etcd `compactMainRev` | In-memory history is lost on restart unless persisted; rebuilding from stored messages misses messages deleted on consumption (our inference). |

## Primary sources (one row per source)

| System | Source | Version / state | Date read | What it shows | Grade |
| --- | --- | --- | --- | --- | --- |
| Kafka | [KIP-854](https://cwiki.apache.org/confluence/spaces/KAFKA/pages/217392092/KIP-854+Separate+configuration+for+producer+ID+expiry) | Shipped 3.4.0 | 2026-12-31 | Sets `producer.id.expiration.ms` (1 day default); expired producer ID silently loses idempotency. | second reader |
| Kafka | [KAFKA-14097](https://issues.apache.org/jira/browse/KAFKA-14097) | Resolved 3.4.0 | 2026-12-31 | Tracks KIP-854 release after default idempotency made producer IDs common. | second reader |
| Kafka | [`ProducerStateManager.java`](https://github.com/apache/kafka/blob/3.9.0/storage/src/main/java/org/apache/kafka/storage/internals/log/ProducerStateManager.java) | 3.9.0 | 2026-12-31 | Per-partition in-memory `HashMap`, no count cap; skips expiry if transaction open (L360); clears on truncate/reload (L393, L540). | second reader, source read |
| Kafka | [`ProducerStateEntry.java`](https://github.com/apache/kafka/blob/3.9.0/storage/src/main/java/org/apache/kafka/storage/internals/log/ProducerStateEntry.java) | 3.9.0 | 2026-12-31 | Retains at most `NUM_BATCHES_TO_RETAIN = 5` recent batch sequences per producer ID (L36, L108). | second reader, source read |
| Kafka | [KAFKA-15063](https://issues.apache.org/jira/browse/KAFKA-15063) | Open (KIP-936) | 2026-12-31 | Warns many producer IDs inside expiry time can still OOM brokers; states a risk, no incident named. | second reader |
| Kafka Streams | [KIP-889](https://cwiki.apache.org/confluence/spaces/KAFKA/pages/235834368/KIP-889+Versioned+State+Stores) | Shipped 3.5.0 | 2026-12-31 | Versioned store `historyRetention` refuses writes older than observed stream time minus retention. | second reader |
| Kafka Streams | [KAFKA-14491](https://issues.apache.org/jira/browse/KAFKA-14491) | Resolved 3.5.0 | 2026-12-31 | Tracks release of KIP-889 versioned key-value stores in Kafka 3.5.0. | second reader |
| Kafka Streams | [`RocksDBVersionedStore.java`](https://github.com/apache/kafka/blob/3.9.0/streams/src/main/java/org/apache/kafka/streams/state/internals/RocksDBVersionedStore.java) | 3.9.0 | 2026-12-31 | Refuses writes past store-local `observedStreamTime - gracePeriod` (warn + metric, L135–138); keeps latest version per key unbounded (L211); `Math.max` lets one future time raise the bar (L141, L171; inferred, no report found). | second reader, source read |
| Kafka | [`TopicConfig.java`](https://github.com/apache/kafka/blob/3.9.0/clients/src/main/java/org/apache/kafka/common/config/TopicConfig.java) | 3.9.0 | 2026-12-31 | Documents `delete.retention.ms` (L126–131): slow consumers reading past this time may miss compacted tombstones. | second reader, source read |
| Cassandra | [Tombstones](https://cassandra.apache.org/doc/5.0/cassandra/managing/operating/compaction/tombstones.html) | 5.0 | 2026-12-31 | Keeps tombstones for `gc_grace_seconds` (10 days default); offline replica past purge resurrects deleted data. | second reader |
| Cassandra | [TWCS](https://cassandra.apache.org/doc/5.0/cassandra/managing/operating/compaction/twcs.html) | 5.0 | 2026-12-31 | Groups writes by time window to free whole SSTables once expired; mixed ages delay freeing, and shadowing checks run by default (`unsafe_aggressive_sstable_expiration` skips them). | second reader |
| Elasticsearch | [Index modules](https://www.elastic.co/guide/en/elasticsearch/reference/8.17/index-modules.html) | 8.17 | 2026-12-31 | `index.gc_deletes` keeps a deleted document's version for `60s` by default. | second reader |
| Elasticsearch | [Delete API](https://www.elastic.co/guide/en/elasticsearch/reference/8.17/docs-delete.html) | 8.17 | 2026-12-31 | Confirms deleted document version remains available for `index.gc_deletes` (60 s default). | second reader |
| Elasticsearch | [`InternalEngine.java`](https://github.com/elastic/elasticsearch/blob/v8.17.0/server/src/main/java/org/elasticsearch/index/engine/InternalEngine.java) | v8.17.0 | 2026-12-31 | Ignores tombstone past `gc_deletes` on lookup (L1042–1045); prunes during delete/refresh at most every quarter window (L1931–1937); marks recovered tombstones for quick removal (L3331–3369). | second reader, source read |
| Elasticsearch | [`LiveVersionMap.java`](https://github.com/elastic/elasticsearch/blob/v8.17.0/server/src/main/java/org/elasticsearch/index/engine/LiveVersionMap.java) | v8.17.0 | 2026-12-31 | Holds tombstones in RAM past refresh (L42–44) until age and replication checks allow removal (L423–432), so RAM can outlive the window. | second reader, source read |
| Elasticsearch | [Issue #101178](https://github.com/elastic/elasticsearch/issues/101178) | Open, unconfirmed | 2026-12-31 | User reports tombstones live in RAM only and vanish on restart without docs noting it. | second reader |
| Elasticsearch | [Issue #170494](https://github.com/elastic/elasticsearch/issues/170494) | Open (8.15.5) | 2026-12-31 | User reports concurrent deletes walking the map left 51 write threads busy; automated check reproduced it, no human maintainer reply. | second reader |
| NATS JetStream | [`server/stream.go`](https://github.com/nats-io/nats-server/blob/v2.10.22/server/stream.go) | v2.10.22 | 2026-12-31 | Tracks `Nats-Msg-Id` in memory for `duplicate_window` (2 min default, capped by `MaxAge` or server limits, L1164–1167, L1220–1245), no count cap (L4008–4017); `rebuildDedupe()` reloads stored messages only (L983–1015). | second reader, source read |
| NATS JetStream | [Issue #6163](https://github.com/nats-io/nats-server/issues/6163) | Open (v2.10.22) | 2026-12-31 | User saw RAM grow ~200 MB to 2 GB in 2 days (under 14 GiB limit; separate earlier run hit limit); maintainer thought duplicate detection held RAM and called 1 year too high. | second reader |
| Amazon SQS FIFO | [Message deduplication ID](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/using-messagededuplicationid-property.html) | Current docs | 2026-12-31 | Stops repeats of `MessageDeduplicationId` for 5 min even after deletion; no knob shown; checks IDs only, not version order. | second reader |
| Amazon SQS FIFO | [Exactly-once](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/FIFO-queues-exactly-once-processing.html) | Current docs | 2026-12-31 | Confirms retrying `SendMessage` inside the 5-minute window adds no duplicate. | second reader |
| etcd | [Maintenance guide](https://etcd.io/docs/v3.5/op-guide/maintenance/) | v3.5 | 2026-12-31 | Compaction bounds MVCC history; reads below it error; `NOSPACE` quota alarm limits cluster to reads and deletes. | second reader |
| etcd | [`kvstore.go`](https://github.com/etcd-io/etcd/blob/v3.5.17/server/mvcc/kvstore.go) | v3.5.17 | 2026-12-31 | Persists `compactMainRev` across restarts (L82, L344–350); refuses compact requests at or below it (L206–211) and hash requests below it (L183–185). | second reader, source read |
| etcd | [`kvstore_txn.go`](https://github.com/etcd-io/etcd/blob/v3.5.17/server/mvcc/kvstore_txn.go) | v3.5.17 | 2026-12-31 | Refuses range reads below `compactMainRev` with `ErrCompacted` (L136–137), without returning the revision. | second reader, source read |
| etcd | [`v3rpc/watch.go`](https://github.com/etcd-io/etcd/blob/v3.5.17/server/etcdserver/api/v3rpc/watch.go) | v3.5.17 | 2026-12-31 | Watch response carries `CompactRevision` (L434); non-zero cancels the watch (L429, L435) and tells callers the horizon. | second reader, source read |
| Apache Flink | [State TTL](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/dev/datastream/fault-tolerance/state/) | 1.20 | 2026-12-31 | Processing-time TTL only; adds per-entry timestamp (8 B RocksDB; wrapper + `long` heap); by default expires on read plus background cleanup. | second reader |
| RocksDB | [`advanced_options.h`](https://github.com/facebook/rocksdb/blob/v9.10.0/include/rocksdb/advanced_options.h) | v9.10.0 | 2026-12-31 | `CompactionOptionsFIFO` deletes oldest whole files once total size exceeds `max_table_files_size` (1 GB default, L69–73). | second reader, source read |
| RocksDB | [`filter_policy.h`](https://github.com/facebook/rocksdb/blob/v9.10.0/include/rocksdb/filter_policy.h) | v9.10.0 | 2026-12-31 | `NewRibbonFilterPolicy` picks Bloom below a user-set level and Ribbon (~30% smaller, higher build CPU/RAM) elsewhere (L169–210); presence only, no rank. | second reader, source read |
| RocksDB | [`block_builder.cc`](https://github.com/facebook/rocksdb/blob/v9.10.0/table/block_based/block_builder.cc) | v9.10.0 | 2026-12-31 | Sorted immutable blocks omit shared prefixes with full-key restarts (L10–32); unshared keys save nothing and add length fields. | second reader, source read |
| LevelDB | [`block_builder.cc`](https://github.com/google/leveldb/blob/1.23/table/block_builder.cc) | 1.23 | 2026-12-31 | Same sorted prefix-compressed block layout (L5–28; restart interval 16 in `options.h` L105). | second reader, source read |
| Rust `hashbrown` | [`src/raw.rs`](https://github.com/rust-lang/hashbrown/blob/v0.17.1/src/raw.rs) | v0.17.1 (Rust 1.99.1) | 2026-12-31 | Power-of-two table, 1 control B/slot, max 7/8 load (L152+, L182–191); past half full, moves to next size up when free slots run out (L2755–2792, L3224+). Steady 2.29x–4.57x is our arithmetic; churn doubling was measured in our own run ([`benchmark.md`](./benchmark.md)). | second reader, source read |
| Rust `BTreeMap` | [`btree/node.rs`](https://github.com/rust-lang/rust/blob/1.85.0/library/alloc/src/collections/btree/node.rs) | 1.85.0 (same 1.99.1) | 2026-12-31 | Fixed-size nodes holding up to 11 entries (`B = 6`, L42–66), avoiding power-of-two doubling cliffs. | second reader, source read |

## What this survey did not verify

- BullMQ, Oban, River, and CRDT tombstones were not surveyed (earlier queue notes sit in
  [`prior-art.md`](../prior-art.md)).
- No surveyed system was installed or run, except Rust's own `HashMap`, which was measured
  (see [`benchmark.md`](./benchmark.md)).
- Whether SQS FIFO has an undocumented override for its 5-minute deduplication window was
  not verified.
- No production incident of a far-future timestamp advancing Kafka Streams
  `observedStreamTime` was found (inferred from `Math.max`, L141, L171).
