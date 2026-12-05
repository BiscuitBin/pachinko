---
title: "Prior art"
kind: "explanation"
audience: [contributor, maintainer, agent]
canonical_for: [prior_art]
requires: []
---

# Prior art

The root module's open question on an equal rank asked for a decision "from the
conflict-resolution literature and from what comparable queues and databases do"; the
maintainer closed it on 2026-11-16 as "reject". This page records what a survey of those
queues and databases found, so that the maintainer can decide the open questions, and
whether to build or adopt, from evidence. The model the candidates were compared with
is the one [`pachinko.allium`](../specs/pachinko.allium) specifies and
[Purpose and scope](../project/purpose-and-scope.md) summarises.

Nothing found reproduces that model. Every piece of it exists somewhere, and the part no
other system was found to have is one rule: a record replaced according to a rank its
publisher supplies, inside a pocket held under a lease. The main survey below was made on
2026-11-12 from documentation and, in three cases, source code; [Evidence for the width of
a rank](#evidence-for-the-width-of-a-rank) was added on 2026-12-05 from a separate reading
of primary documentation, specifications and two source files. No candidate was installed
or run, and every statement about a product is that product's documentation or source as
read on its stated date.

## How to read the evidence

Each claim carries the grade of the reading behind it.

- **Three readers:** three independent verifiers voted on the claim against its source.
- **Second reader:** a separate reader, asked to refute the claim, re-read the cited
  source and the claim held.
- **One reader:** one reader fetched the official page and quoted it. Nobody checked the
  reading.
- **Source read:** added where the claim rests on source code and not on documentation.

Where no grade is given, the claim is one reader's. "Not found" means the pages read are
silent; it does not mean the feature is absent. "Not verified" means a primary source
could not be reached or did not answer the question. A dash is a cell the survey left
blank.

This page uses the project's words for this queue: pocket, record, rank, supersede,
lease, consumer and publisher ([Terminology](../project/terminology.md)). Another
system's description keeps that system's words, so a session, a message group or a job
appears where its documentation says so.

## Verdict

| Lens | Verdict | Nearest |
| --- | --- | --- |
| Same problem: one consumer at a time for each pocket, the newest state of each key wins, and pockets are handed out fairly | None as one product | BullMQ Pro and Hatchet reach all three, but their "newest" is the newest to arrive |
| Same outcomes | None | No queue found makes an older version that arrives late lose. Only stores do: Elasticsearch external versioning, DynamoDB conditional writes and PostgreSQL's `ON CONFLICT ... WHERE` |
| Same model: a lease on a whole pocket, one ranked record for each key inside it, and a newer version that waits out the lease | None | Azure Service Bus sessions for the lease; the Kubernetes client-go workqueue for deferring while held; `leasedkeyq`, an alpha in-process Python library, for a keyed, leased queue that updates a waiting value in place |

Every "keep the newest" mechanism found in a queue decides by arrival order. The verdict
covers the systems read and no others;
[What this page does not establish](#what-this-page-does-not-establish) lists the limits.

## The closest neighbours

The survey graded each candidate against six properties of the model and one of the
hand-out order:

- **Lease:** an exclusive, renewable lease on a whole pocket, pulled in several batches.
- **Rank:** one record for each key, superseded in place by publisher rank, with a lower
  rank answered stale.
- **Deferral:** a newer version waits while the older one is held.
- **Expiry:** a lapsed lease returns the pocket with its position kept, and repeated
  lapses park the pocket.
- **Retention:** superseded records and dead letters are kept for a TTL.
- **Surface:** acks that name a version, atomic batches, a write-ahead log and HTTP/JSON.
  The write-ahead log comes from the maintainer's working notes, which the survey took
  as part of its baseline; the root module does not specify one.
- **Fairness:** fairness between pockets when they are handed out.

"Arrival" marks a mechanism that decides by arrival order and compares no rank.

| Candidate | Lease | Rank | Deferral | Expiry | Retention | Surface | Fairness | Grade |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Azure Service Bus sessions | yes, mostly | no | not found | partial | partial | partial | not found | Second reader |
| BullMQ with BullMQ Pro groups | partial | partial (arrival) | yes (arrival) | not found for groups | partial | not found | yes | Second reader |
| Hatchet concurrency keys | partial | partial (arrival) | partial | not found | not found | not found | yes | Three readers and second reader for the strategies; one reader for the rest |
| client-go workqueue | partial | partial | partial | no | no | no | FIFO only | Three readers, second reader, source read |
| SQS FIFO message groups | partial | no | no | partial | partial | not assessed | no | Three readers, second reader |
| Elasticsearch external versioning | no | partial (the rank rule: yes) | no | no | – | no | – | Three readers, second reader |
| ActiveMQ Artemis last-value queue | no | partial (arrival; moves to the tail) | partial | – | – | – | – | Three readers, second reader, source read |
| PostgreSQL libraries (pgmq, Graphile Worker, pg-boss, Oban, River) | partial; in the paid editions of Oban and River | no, or partial (arrival) | no, or partial | partial, for each job, or not found | partial; not found for Graphile Worker | SQL, partial or no | yes for pgmq, partial for Oban Pro, otherwise not found | One reader |
| Temporal, one workflow for each entity | partial | no; left to workflow code | partial | no | – | no | partial | Three readers for part; one reader for the rest |
| `leasedkeyq` | partial (a lease for each key, not each pocket) | partial (in place, no rank) | configurable: update, reject or buffer | partial | no | no (in memory) | FIFO only | One reader |

The survey ranked five of these closest. The PostgreSQL row is taken apart under the
fifth.

### Azure Service Bus sessions

Service Bus has the same lease model. A receiver that accepts a session "holds an
exclusive lock on all messages with that session's session ID", can renew that lock, and
can ask for the next available session without naming it
([Message sessions](https://learn.microsoft.com/en-us/azure/service-bus-messaging/message-sessions),
[`AcceptNextSessionAsync`](https://learn.microsoft.com/en-us/dotnet/api/azure.messaging.servicebus.servicebusclient.acceptnextsessionasync)).
The default lock lasts one minute and the longest five.

It lacks any supersede. Duplicate detection is by `MessageId` and drops the later
message, so the first wins. Delivery counts and dead-lettering apply to one message:
after `MaxDeliveryCount` deliveries, ten by default, the message moves to the dead-letter
queue and the receiver carries on with the session, so nothing parks a failing session.
Dead letters have "no automatic cleanup". No deferral of a newer version, no statement
of fairness or of the order in which sessions are offered, and no REST API for sessions
were found. The second reading added caveats to "yes, mostly": receiving in batches
under one session lock is inherited from the receiver type and not stated outright;
takeover after the lock expires is implied; exclusivity is the default and not the only
mode; and a receiver may name the session it wants.

Reproducing the model on it would take a versioned store beside the broker holding one
record for each key, with the session carrying only "this pocket has work". That is two
systems to keep consistent, with the rank rule outside the broker.

### BullMQ with BullMQ Pro groups

BullMQ is the nearest on outcomes: one job at a time for each group, round-robin between
groups, and the newest waits while one is active. The open-source `keepLastIfActive`
deduplication stores a new job's data while a job with the same ID is active and, when
that job finishes, creates a job from the latest stored data
([Deduplication](https://docs.bullmq.io/guide/jobs/deduplication)). Pro groups are
processed "in a 'round-robin' fashion", with a concurrency setting for each group
([Groups](https://docs.bullmq.io/bullmq-pro/groups)).

It lacks a rank: deduplication goes by arrival with no version comparison, so an older
version that arrives late wins. No lease held across pulls, no automatic parking of a
group and no dead-letter queue were found on the documentation pages read; the marketing
page lists dead-letter queues, and no documentation page was found behind that. The
second reading confirmed both quotations and found three points implied and not stated:
that the active job keeps running, that deduplication is scoped to the queue and not the
group, and that a group's concurrency may be one. BullMQ Pro is a commercial licence;
the pricing page showed the Standard plan at $1,395 a year for each deployment. BullMQ
runs on Redis, on compatible stores, and on PostgreSQL; whether Pro groups work on
PostgreSQL is not stated.

Reproducing the model on it would take deduplication IDs composed from the pocket and the
record key, and a rank check in the worker against an outside store.

### Hatchet

Hatchet covers the same ground as BullMQ Pro, with thinner documentation of a key for
each record. `GROUP_ROUND_ROBIN` gives fairness between groups, and
`CANCEL_QUEUED_EXCEPT_NEWEST` keeps the most recently queued run for a key, by arrival
([Concurrency](https://docs.hatchet.run/v1/concurrency)). A caller may set a priority
from one to three, which orders pickup and is not said to decide which run is cancelled.
It lacks what BullMQ lacks. Combining a key for the pocket with a record key is
undocumented beyond one round-robin example, so whether the combination works is not
known.

### client-go workqueue

The Kubernetes controller workqueue has the same deferral logic, in one process and in
memory. Adding an item that is being processed marks it dirty and does not queue it, and
`Done` queues it again if it is dirty
([`queue.go`](https://github.com/kubernetes/client-go/blob/master/util/workqueue/queue.go)).
It has no lease, timeout, payload, version or persistence, so an item whose worker never
calls `Done` is never handed out again. A workqueue in the Go project Rune, published in
2026, has the same state machine (one reader). Everything else in the model would be
new work on top of either.

### PostgreSQL, hand-built

Every primitive exists and is documented: `FOR UPDATE SKIP LOCKED`, advisory locks, and
`ON CONFLICT DO UPDATE ... WHERE` for an insert that replaces only on a comparison
([`SELECT`](https://www.postgresql.org/docs/current/sql-select.html),
[Explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html),
[`INSERT`](https://www.postgresql.org/docs/current/sql-insert.html)). No write-up or
library was found that combines a claim on a whole pocket, a ranked replacement and a
fair order between pockets. The libraries each hold one or two pieces (all one reader):

| Library | Lease | Rank | Deferral | Expiry | Retention | Surface | Fairness |
| --- | --- | --- | --- | --- | --- | --- | --- |
| pgmq grouped FIFO reads | partial | no | no | partial | partial | SQL only | yes |
| Graphile Worker | partial | partial (arrival) | partial | not found | not found | SQL only | not found |
| pg-boss | partial | partial (arrival) | partial | partial | partial | partial | not found |
| Oban and Oban Pro | partial (Pro) | partial (arrival) | no | for each job | partial | no | partial (Pro) |
| River and River Pro | partial (Pro) | no | partial (Pro) | partial (Pro) | partial | no | not found |

pgmq has grouped reads that skip a group whose head is in flight, and a round-robin read
([FIFO queues](https://pgmq.github.io/pgmq/latest/fifo-queues/)). Graphile Worker
replaces a waiting job by `job_key` and, when that job is running, schedules a second
job and leaves the running one alone
([Job key](https://worker.graphile.org/docs/job-key)). pg-boss has a policy of one
queued and one active job for a key ([Queues](https://pgboss.io/api/queues)). River Pro
sequences run a key's jobs one at a time and halt on a discarded job
([Sequences](https://riverqueue.com/docs/pro/sequences)).

## Build or adopt

Nothing found can be adopted as it stands. Each path below leaves the rank rule, the held
record with its deferred successor, and the parking of a whole pocket to be built.

| Path | What it gives | What is still to build |
| --- | --- | --- |
| PostgreSQL tables | Durability, transactions, atomic ack batches, the replace-on-comparison insert | A sweeper for lapsed leases, the held record with its deferred successor, parking, the decay of retained records, the HTTP service |
| Service Bus sessions with a versioned store | The lease, recovery, dead-lettering of single messages | Rank, deferral, parking, fairness, consistency between the two systems; it runs on Azure only |
| BullMQ Pro | Exclusion, fairness, deferral of the newest by arrival | Rank, the lease's behaviour, parking; it needs a commercial licence and Redis or PostgreSQL |
| Temporal, one workflow for each pocket | Exclusion, durable state, fairness keys | All of the queue's logic as workflow code; a limit of 10,000 signals on a workflow's history forces Continue-As-New ([Limits](https://docs.temporal.io/workflow-execution/limits)) |

The PostgreSQL row is an inference from the documented primitives, not a finding: no
reader produced a costed design and nothing was built. On that inference it is the one
path of the four that would keep the model's rules in a single system, and it would put
a database to operate where the maintainer's working notes plan a write-ahead log. This
page does not weigh the paths against building the service as the root module has it.

## What is distinct

The survey's statement of what sets the model apart, in this project's words:

> A queue where the unit of lease is a whole pocket and the unit of storage is one
> publisher-ranked record for each key: a lower rank loses at publish time even if it
> arrives last, and a higher one waits out the lease instead of disturbing it.

Against each family of neighbours, that is:

- **Session and message-group queues** (Service Bus sessions, SQS FIFO): it adds
  supersession by rank, so a backlog collapses to the newest state of each key.
- **Last-value and compaction systems** (Artemis, NATS JetStream, Kafka, EMQX): rank in
  place of arrival, a kept position, and exclusion for each pocket.
- **Job engines with concurrency keys** (BullMQ Pro, Hatchet, Inngest, Oban Pro): a lease
  the consumer holds across pulls in place of a cap on dispatch, and rank.
- **The controller workqueue:** the same idea of deferring a repeat while its key is
  held, as a network service with payloads, ranks and leases.

The statement is supported against the systems this page and the survey's notes list,
and against no others.

## Evidence for the open questions

This research covers the eight questions the root module carried when it was done.
The maintainer has since closed six of them, questions 1, 3, 4, 5, 7 and 9. Questions 10 and 11
came later, from the wave's code review, have no section here, and are closed too. Each section below lists what comparable systems
do, in the module's order, and ends with what was not found. None of it answers
a question: the questions stay the maintainer's, as
[Specifications](specifications.md) explains. Items are one reader's unless marked.

### Equal rank, different payload

The question lists four options, and each has a precedent.

- **Reject.** Elasticsearch's `external` version type accepts a write only when its
  version is strictly higher than the stored one, and otherwise answers HTTP 409
  ([Index API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-index);
  three readers, second reader). A DynamoDB conditional write that checks the version is
  equal lets the first commit win
  ([Working with items](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html)).
- **Last arrival wins.** Elasticsearch's `external_gte` also accepts an equal version;
  the reference says it "should be used with care", and the 8.19 guide that it "can
  result in loss of data" (three readers, second reader). Kafka's KIP-280 proposal
  breaks a tie by the highest offset; the proposal is marked accepted and its page names
  no release (no address was recorded for it). In a Kafka Streams versioned state store,
  a second put with the same key and timestamp replaces the first
  ([KIP-889](https://cwiki.apache.org/confluence/display/KAFKA/KIP-889%3A+Versioned+State+Stores)).
- **Keep both.** Riak keeps siblings when `allow_mult` is true
  ([Conflict resolution](https://docs.riak.com/riak/kv/latest/developing/usage/conflict-resolution/);
  from a summarised tail of the page). The multi-value register of the CRDT report below
  retains both values.
- **Configurable.** Elasticsearch chooses the version type on each request, and BullMQ
  the deduplication mode on each job.
- **First wins** is the default of every deduplication feature read: SQS (second
  reader), Service Bus, Cloud Tasks, River, Sidekiq and JetStream's `Nats-Msg-Id`.

Two sources follow a fifth pattern, which the question does not list: a tie is either
ruled out or settled by a rule that ignores arrival.

- **Unique ranks.** The last-writer-wins register in Shapiro and others' CRDT report
  (RR-7506, section 3.2.1) assumes the tie away: "Timestamps are assumed unique, totally
  ordered, and consistent with causal order", for example a counter for each replica
  joined to a unique replica identifier. It gives no tie-break, and its two
  specifications differ on a tie: the state-based merge lets the incoming value win and
  the operation-based one ignores it. The report was read from
  [a mirror](https://ondoc.logand.com/d/8218/txt), because the publisher's host refuses
  automated readers.
- **A deterministic rule on the payload.** Cassandra settles equal timestamps without
  regard to arrival: a tombstone or an expiring cell beats a live one, and between two
  live cells the greater value wins
  ([`Cells.java`](https://raw.githubusercontent.com/apache/cassandra/cassandra-5.0/src/java/org/apache/cassandra/db/rows/Cells.java),
  source read on 4.1 and 5.0). Its user documentation only warns that ties can reorder
  a batch. Under such a rule the outcome is the same in whatever order the writes
  arrive or are replayed.

Not found: a queue's answer to an equal rank. Every keep-the-newest mechanism found in
a queue decides by arrival order, so the precedents above come from stores. What users
of these systems expect, which the question also asks for, was not surveyed. The
maintainer closed the question on 2026-11-16 as "reject", the first option above: a
publish at the stored rank is rejected and changes nothing.

### Reading superseded and dead-letter records

- **A listing with a redrive an operator starts.** SQS moves messages from a dead-letter
  queue back to the source queue on request
  ([Dead-letter queue redrive](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-configure-dead-letter-queue-redrive.html)).
  Service Bus resubmits from the portal's explorer, and has "no automatic cleanup".
  Sidekiq has a Dead tab with a manual retry; River Pro a dead-letter table retried
  through an API; pg-boss a `redrive()` call.
- **A consumable stream.** RabbitMQ's dead-letter exchanges are ordinary exchanges
  ([Dead letter exchanges](https://www.rabbitmq.com/docs/dlx)). A Pub/Sub dead-letter
  topic needs its own subscription. Confluent share groups write exhausted records to a
  dead-letter topic.
- **Replay in bulk by a filter.** Inngest and Trigger.dev replay runs chosen by status
  and time range.
- **An advisory only.** JetStream has "no built-in dead-letter queue" and publishes an
  advisory.

Not found: anything that keeps superseded versions as a readable set with a TTL. The
nearest are incidental: Kafka's older versions linger until the log cleaner runs, and
Inngest leaves a deduplicated event visible in its event history.

### Capacity

- **Reject the publish when full.** RabbitMQ's `reject-publish` overflow setting
  ([Queue length limit](https://www.rabbitmq.com/docs/maxlength)); JetStream's
  discard-new policy; BullMQ Pro's `maxSize`, which throws; Trigger.dev's queue size
  limit, which rejects new triggers.
- **Drop the oldest.** RabbitMQ's `drop-head` and JetStream's discard-old, each the
  default.
- **A bound by count and by age together.** Sidekiq's dead set holds 10,000 jobs or six
  months.

Every broker read offers a way to reject a publish for capacity, and two drop the oldest
message by default. The root module's `NeverRefusedForCapacity` guarantee sheds retained
records and never a record. Not found: anything on the order in which retained records
are shed, or on spilling to disk; the survey recorded nothing on either. The maintainer
closed this question, question 3, on 2026-11-24: superseded records are removed first,
oldest first, then dead letters, oldest first; no record is removed or bounded, and no
publish is refused.

### Routing by worker pool or priority

Everything read uses separate queues together with a priority field. Temporal dispatches
a higher priority before it applies fairness
([Task queue priority and fairness](https://docs.temporal.io/develop/task-queue-priority-fairness)).
RabbitMQ has consumer priority. Trigger.dev sets a machine preset on each task.

Not found: a system that makes the worker pool a property of a group. The maintainer
closed this question, question 4, on 2026-11-24: worker pools and priority classes run
as separate deployments.

### Adaptive lease TTL

One direct precedent was found. Google Pub/Sub's Python, Go and Java client libraries
"use the 99th percentile of acknowledgment delay to determine the length of each
extension", within configured bounds
([Lease management](https://docs.cloud.google.com/pubsub/docs/lease-management)). The
adaptation is in the client, not the service. SQS, Service Bus and Kafka share groups
document a fixed timeout with an explicit renewal; Oban, River and Hatchet document
fixed timeouts.

Not found: a service, among those read, that derives its own timeout from the durations
it observes. The maintainer closed this question, question 5, on 2026-11-23: `lease_ttl`
stays one fixed config value, a liveness timeout that a live consumer renews.

### A new pocket jumping the queue

FQ-CoDel puts a new queue on a separate list that is served first, and moves a new queue
that empties to the end of the old list before removing it, a step the specification
calls "crucial to prevent starvation"
([RFC 8290](https://www.rfc-editor.org/rfc/rfc8290.html), read in full). SQS fair queues
deliver a quiet tenant's messages ahead of a noisy one's
([Fair queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-fair-queues.html);
three readers), on standard queues only.

Not found: any job engine that documents it. The Deficit Round Robin paper was not read.

### Reviving a parked pocket

- **An operator's action.** River Pro sequences halt on a discarded job and resume when
  an operator retries it. BullMQ Pro and Trigger.dev pause and resume a group or a key.
  Sidekiq's poison pills, jobs recovered three times in 72 hours, are retried from its
  web interface.
- **A cooldown.** None was found for a group. Backoff lists for single messages exist,
  in JetStream and in RabbitMQ's delayed retry.

Parking a whole group automatically was itself found in two places only: River Pro's
sequence halt, and pg-boss's `key_strict_fifo` policy, which "holds back successors
while a job with the same key is active, in retry, or failed".

Not found: a parked group revived by a timer. The maintainer closed this question,
question 7, on 2026-11-23: only a publish revives a parked pocket.

### A key re-published within the lease

- **Treated as new work.** The client-go workqueue (three readers, second reader).
  Sidekiq and Faktory release the unique lock on success. BullMQ ignores a duplicate
  only until the job completes.
- **Blocked for a period.** Oban's default uniqueness counts completed jobs
  ([Unique jobs](https://hexdocs.pm/oban/unique_jobs.html)). River blocks until the
  completed job is pruned. Trigger.dev keeps an idempotency key for 30 days.

For the neighbouring case, a publish while the key is still held, `leasedkeyq` makes it
a choice on each call between updating the held value, rejecting, and buffering a second
copy ([`leasedkeyq`](https://github.com/nickweedon/leasedkeyq)).

Not found: anything that compares the new publish with the version just settled.
The maintainer closed this question, question 9, on 2026-11-13: an acked or nacked
record stays held until its lease ends, so a publish of its key is judged against it,
and a newer version waits behind it rather than becoming new work
([decision 0020](../decisions/0020-held-set-until-lease-ends.md)).

## Evidence for the width of a rank

[`pachinko.allium`](../specs/pachinko.allium) declares `rank` (on `Record.rank`,
`Record.held_rank`, `SupersededRecord.rank`, `DeadLetter.rank` and the `Publish` trigger)
as an unbounded `Integer`, while `libpachinko` stores a `Rank` in a signed 64-bit integer
(`i64`), the service carries it as a bare JSON number ([HTTP API](../reference/http-api.md)),
and the Python double holds it in an unbounded `int`. On 2026-11-24 the maintainer ruled
that the specification will bound a rank, after researching what comparable systems use
for a caller-supplied "higher wins" number and why; no bound is chosen until the
maintainer rules on the options below. Every entry in the table below was read on
2026-12-05 from primary documentation, specifications or source code (one reader unless
marked second reader; source reads are marked).

| Source | Number | Type, width and signedness | Caller-supplied | Wire or JSON form | Stated reason | Citation (read 2026-12-05) |
| --- | --- | --- | --- | --- | --- | --- |
| Elasticsearch external versioning | Document `version` (`version_type=external` or `external_gte`) | Signed 64-bit integer (`long`), non-negative: "greater than or equal to `0`, and less than around `9.2e+18`" (API reference: "a non-negative long number") | Yes | HTTP query parameter (`?version=2&version_type=external`), not in the JSON body | Reason not stated in the source | [Index API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index), [Index API 8.19](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/docs-index_.html) |
| Cassandra write timestamps | Cell mutation timestamp (`USING TIMESTAMP`) | Signed 64-bit integer (`long`, source read), in microseconds; epoch and any narrower bounds not stated in the CQL passage read | Yes (optional via `USING TIMESTAMP`; coordinator defaults to current time in microseconds; driver-level native protocol timestamp passing not verified) | CQL `USING TIMESTAMP` integer literal (native protocol wire framing not verified) | Reason for the 64-bit width not stated in the source | [CQL 4.1](https://cassandra.apache.org/doc/4.1/cassandra/cql/cql_singlefile.html), [`Cell.java`](https://raw.githubusercontent.com/apache/cassandra/cassandra-5.0/src/java/org/apache/cassandra/db/rows/Cell.java) (source read) |
| etcd | Store `revision`, key `create_revision`, `mod_revision` and `version` | Signed 64-bit integer (`int64`) | No (system-assigned; callers pass revisions in queries, transaction comparisons, watch `start_revision` and compaction requests, never to assign a write's revision) | Binary gRPC `int64`; JSON strings (for example `"revision":"2"`) in the gRPC JSON gateway | Reason for quoting 64-bit integers not stated on the etcd gateway page (follows Protobuf's JSON mapping; the gateway exists for languages without gRPC) | [Learning API v3.7](https://etcd.io/docs/v3.7/learning/api/), [gRPC gateway v3.7](https://etcd.io/docs/v3.7/dev-guide/api_grpc_gateway/) |
| Kafka | Partition `baseOffset` / `offset`, record-batch `baseTimestamp` / `maxTimestamp`, and Kafka Streams versioned-store `timestamp` | Signed 64-bit integer (`int64` on batches, with per-record `offsetDelta: varint` and `timestampDelta: varlong` in v2; Java `long` in KIP-889) | Offset: no (broker-assigned). Timestamp: yes under `CreateTime`, broker-overwritten under `LogAppendTime`. Versioned state store: yes (`put(key, value, timestamp)` retains history within grace period and `get(key)` returns the highest-timestamp record) | Binary Kafka protocol; Java `long` API in Kafka Streams | Reason not stated in the source | [Message format 3.4](https://kafka.apache.org/34/implementation/message-format/), [KIP-889](https://cwiki.apache.org/confluence/spaces/KAFKA/pages/235834368/KIP-889+Versioned+State+Stores) |
| NATS JetStream | Stream sequence (`seq` in `PubAck`) | Unsigned 64-bit integer (`uint64`, minimum `0`; the schema page prints `Maximum: 18446744073709552000`, which exceeds `2^64 - 1` by 385) | Stream sequence: no on publish (server-assigned; callers send `Nats-Expected-Last-Sequence` and `Nats-Expected-Last-Subject-Sequence` for optimistic concurrency, and `Nats-Batch-Sequence` to order messages within an atomic batch; stream-creation sequence options not verified on the pages read) | JSON `integer` in `PubAck`; text header values on publish | Reason not stated in the source | [`PubAck` schema](https://docs.nats.io/reference/2.12/jetstream/api/stream/pub-ack), [JetStream headers](https://docs.nats.io/reference/jetstream/api/headers) |
| MongoDB cluster time | `$clusterTime.clusterTime` (called a "timestamp" in `db.adminCommand()`; BSON Timestamp is type 17) | 64-bit unsigned (`uint64` in BSON spec): top 32 bits are seconds since the Unix epoch (`time_t`), bottom 32 bits are an incrementing ordinal within that second | No (internal logical clock; "For internal use only") | BSON little-endian 8-byte `uint64`; Extended JSON v2 splits BSON Timestamp into `{"$timestamp": {"t": <t>, "i": <i>}}` | Reason not stated in the source | [BSON types](https://www.mongodb.com/docs/manual/reference/bson-types/), [BSON specification](https://bsonspec.org/spec.html), [Extended JSON](https://www.mongodb.com/docs/manual/reference/mongodb-extended-json/), [`db.adminCommand()`](https://www.mongodb.com/docs/manual/reference/method/db.admincommand/) |
| PostgreSQL LSN | `pg_lsn` (`XLogRecPtr`, byte offset in the WAL) | 64-bit unsigned integer (`0/00000000` to `FFFFFFFF/FFFFFFFF`) | No (internal WAL pointer) | Text as two hexadecimal numbers of up to 8 digits separated by a slash, such as `16/B374D848` | Reason not stated in the source (beyond naming a byte position in the WAL stream) | [`pg_lsn` type](https://www.postgresql.org/docs/current/datatype-pg-lsn.html) (second reader) |
| PostgreSQL `xid8` | 64-bit full transaction ID (`FullTransactionId`) | Unsigned 64-bit integer (`uint64`, source read; the doc pages state 64-bit without stating signedness) | No (assigned sequentially by PostgreSQL) | SQL `xid8` value (internal `uint64` combining a 32-bit epoch and 32-bit `xid`; wire and text formatting not verified in the pages read) | Avoids the 32-bit `xid` wraparound every 4 billion transactions; does not wrap around or get reused during the life of a cluster | [Transaction IDs](https://www.postgresql.org/docs/current/transaction-id.html), [Object identifier types](https://www.postgresql.org/docs/current/datatype-oid.html), [`transam.h`](https://raw.githubusercontent.com/postgres/postgres/REL_17_STABLE/src/include/access/transam.h) (second reader, source read) |
| Protobuf JSON mapping (ProtoJSON) | 64-bit integer fields (`int64`, `uint64`, `fixed64`, `sint64`, `sfixed64`) | Signed and unsigned 64-bit integers | Applies to any 64-bit integer schema field | Emitted as JSON decimal strings (for example `"1"`, `"-10"`); parsers accept strings or numbers (advising double-precision coercion on bare numbers) | Many JSON implementations follow JavaScript and parse numbers as binary64, silently losing precision above `2^53`; emitting strings prevents precision loss across implementations (citing RFC 8259 and OpenAPI `int64`) | [ProtoJSON format](https://protobuf.dev/programming-guides/json/) |
| RFC 8259 section 6 | JSON `number` | Unbounded decimal grammar; implementations may set range and precision limits | Applies to any JSON number | Bare JSON number | Recommends expecting no more than IEEE 754 binary64 for interoperability; states that integers in `[-(2^53)+1, (2^53)-1]` are interoperable in that binary64 implementations agree exactly on their values | [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html) (second reader) |
| ECMAScript (ECMA-262) | `Number.MAX_SAFE_INTEGER` and `Number.MIN_SAFE_INTEGER` | Exact integer bounds for IEEE 754-2019 binary64: `-(2^53 - 1)` to `2^53 - 1` (`±9007199254740991`) | Applies to JavaScript `Number` values | Standard JavaScript `Number` values (used by JSON parsers that decode numbers into IEEE 754 binary64) | Outside `[-(2^53 - 1), 2^53 - 1]`, rounding means exactness and distinguishability are no longer guaranteed for every integer (for example `2^53` and `2^53 + 1` both evaluate to `9007199254740992`) | [ECMA-262 Numbers and Dates](https://tc39.es/ecma262/2024/multipage/numbers-and-dates.html) |

Three patterns stand out from the eight data-system rows (across seven systems, with
PostgreSQL supplying both `pg_lsn` and `xid8`) and three specifications above:

- **Every database, log and queue read uses 64-bit integers for its ordering numbers**,
  whether caller-supplied (Elasticsearch external versions, Cassandra write timestamps,
  Kafka `CreateTime` and Streams versioned-store timestamps) or system-assigned (etcd
  revisions, Kafka offsets, NATS stream sequences, MongoDB BSON Timestamps, PostgreSQL
  `pg_lsn` and `xid8`). Three of the seven systems (three of the eight data-system rows)
  allow a caller to supply a "higher wins" ordering number directly (Elasticsearch
  external versions, Cassandra write timestamps, and Kafka Streams versioned-store
  timestamps). The remaining five rows are system-assigned and are weaker precedent for a
  caller-supplied rank.
- **Systems that carry 64-bit integers over JSON use three distinct wire shapes.**
  ProtoJSON emits 64-bit integers as JSON decimal strings specifically to avoid silent
  binary64 precision loss above `2^53`, as RFC 8259 section 6 warns; etcd's gRPC JSON
  gateway follows that Protobuf JSON mapping. MongoDB's Extended JSON splits a BSON
  Timestamp into two 32-bit integers (`t` and `i`). NATS JetStream emits `seq` as a bare
  JSON integer; its published `PubAck` schema prints `Maximum: 18446744073709552000`
  (385 above `2^64 - 1`, with the cause of that published figure and server behaviour at
  the limit unverified).
- **Top-bit-set 64-bit values do not fit in a signed 64-bit integer.** MongoDB's BSON
  Timestamp packs a 32-bit Unix-epoch second count into the top 32 bits of a `uint64` and a
  32-bit ordinal into the bottom 32 bits. By arithmetic, the 32-bit unsigned second count
  reaches `2^31` (`2,147,483,648`) on 2038-01-19T03:14:08Z and reaches `2^32 - 1` on
  2106-02-07T06:28:15Z; any encodable BSON Timestamp in that interval has bit 63 set,
  exceeding `i64::MAX` (`2^63 - 1`), so it cannot be held as a non-negative signed 64-bit
  rank (reinterpreting it as signed `i64` wraps it negative).

### Options for the rank width

The four options below are laid out for the maintainer's ruling; none is chosen here.

| Option | What it means for this queue (from repository facts and the sources above) |
| --- | --- |
| **A.** 64-bit signed (`-2^63` to `2^63 - 1`), bare JSON number as built | No Rust library or HTTP wire change; `pachinko.allium` gains a bound matching today's `Rank(i64)`, the Python double (currently unbounded `int`) adds enforcement of the signed 64-bit bound, and S019's four extreme values (`-2^63`, `-2^63 + 1`, `2^63 - 2`, `2^63 - 1`) become every implementation's boundary. Negative ranks stay valid. Matches the signed 64-bit width of Elasticsearch (non-negative), Cassandra and Kafka. A binary64 JSON client still silently loses precision on some ranks outside `[-(2^53 - 1), 2^53 - 1]` (for example `2^53 + 1` rounds to `2^53`), and packed unsigned 64-bit values with bit 63 set (such as an encodable MongoDB BSON Timestamp from 2038-01-19T03:14:08Z through 2106-02-07T06:28:15Z) do not fit. |
| **B.** 53-bit safe integers (`-(2^53 - 1)` to `2^53 - 1`, or `0` to `2^53 - 1`) | Every valid rank survives any IEEE 754 binary64 JSON client unchanged, matching RFC 8259 section 6's interoperable integer range (or its non-negative subset) and ECMA-262's `MIN_SAFE_INTEGER`..`MAX_SAFE_INTEGER`. Ranks the library accepts today become out of range — including S019's four values — so `Rank`, the service, the double, `docs/reference/http-api.md` and S019 all change to refuse out-of-range values (the refusal's name and validation boundary wait on the follow-up with T43). Whether negative ranks stay valid is part of the choice; disallowing them also invalidates S018 and `Rank`'s negative doctests. |
| **C.** 64-bit signed (`-2^63` to `2^63 - 1`), decimal string on the wire | The library (`Rank(i64)`) and specification bound match option A, and the Python double adds enforcement of the signed 64-bit bound, while the HTTP wire format follows ProtoJSON and etcd's gRPC gateway by carrying `rank` as a JSON decimal string. Avoids binary64 precision loss end to end when clients send and read decimal strings (if bare numbers remain accepted on input, a binary64 publisher intending `2^53 + 1` can still transmit `2^53` before the server sees it). Breaking change to the HTTP API: `PublishBody`, `BatchRow`, `RecordReply`, `LeaseRecordReply`, `docs/reference/http-api.md` and S019's wire driver all change. |
| **D.** Unsigned 64-bit (`0` to `2^64 - 1`) | Top-bit-set 64-bit values fit (including packed `uint64` timestamps like MongoDB's BSON Timestamp in 2038–2106, NATS stream sequences and PostgreSQL `pg_lsn`/`xid8`). Negative ranks — which `Rank`'s doctests, S018 and S019 use today — become invalid, so `Rank`, the HTTP types, the double, `docs/reference/http-api.md` and S018/S019 change. Leaves the JSON wire precision question of option A open unless paired with string encoding as in option C. |

## What this page does not establish

- **Most rows had one reader.** Every claim graded one reader is a single reading of
  official pages. In the 2026-11-12 survey, several long pages reached the reader cut
  short and partly summarised: Pulsar's Key_Shared description, KIP-932, Confluent's
  share-group page, the Elasticsearch API reference and Riak's conflict-resolution page;
  the claims with three readers covered nine candidates, and the second reader re-read 13
  claims (ten held as written, three needed the qualifications given above and none was
  refuted). In the 2026-12-05 rank-width reading, a second reader re-read all 11 rows:
  three (`PostgreSQL LSN`, `PostgreSQL xid8` and `RFC 8259 section 6`) held as written
  and carry the second-reader grade, while the other eight were revised with the
  qualifications above and stay one reader.
- **Three things need a test and not more reading:** whether Hatchet's combination of
  two keys works; whether BullMQ's `keepLastIfActive` with composed IDs and Pro groups
  behaves as one record for each key in each pocket; and in what order Service Bus
  offers its "next available" session.
- **The Deficit Round Robin paper was not read** in its primary form. Six hosts were
  tried and none gave readable text. What a secondary source says of it does not cover
  where a newly active flow is placed, so RFC 8290 is the only primary source here for
  the question of a new pocket jumping the queue. The Kafka-compatible forks were not
  read either.
- **The candidates listed are not all that exist.** The survey read more than thirty
  systems and this page carries those that bear on a decision. A system absent from both was
  not assessed.
- **Nothing was run.** Behaviour under load, at a failure or at the edge of a documented
  limit is as the documentation or source states it, on 2026-11-12 for the main survey and
  on 2026-12-05 for the rank-width section.
- **Unverified points in the rank-width reading (2026-12-05).** Whether Cassandra reserves
  any sentinel values inside its signed 64-bit write timestamp was not verified on the CQL
  page read. Kafka's KIP-280 wiki page was not fetched directly (only a mailing-list thread
  was reached), so KIP-280 is not cited as a shipped broker feature. Whether MongoDB's own
  server currently enforces a 2038 cap on `$clusterTime` was not verified from primary
  documentation because the Jira and community links returned by search redirected to the
  community landing page; the 2038 top-bit consequence above rests on the verified BSON
  Timestamp layout (`uint64` with 32-bit epoch seconds in the high bits) and arithmetic.

## Related pages

- [Specifications](specifications.md)
- [Purpose and scope](../project/purpose-and-scope.md)
- [Terminology](../project/terminology.md)
- [Decision 0019](../decisions/0019-service-runtime-tokio-and-http.md), which closed
  question 8, one of the nine questions no longer in the module
- [Decision 0020](../decisions/0020-held-set-until-lease-ends.md), why a record stays
  held until its lease ends, the answer that closed questions 9 and 10
- [`pachinko.allium`](../specs/pachinko.allium), the root module
- [HTTP API](../reference/http-api.md), the wire shape that carries `rank` as a JSON number
