# Prior art: the full survey

> Archived from the handbook on 2026-12-29 and kept as it was, apart from its relative links. It is
> research, not a work order. The words "the implementation" and "today" describe the code removed in
> [decision 0037](../../docs/decisions/0037-clean-slate.md). The short version is
> [Prior art](../../docs/explanation/prior-art.md).

The root module's open question on an equal rank asked for a decision "from the
conflict-resolution literature and from what comparable queues and databases do"; the
maintainer closed it on 2026-11-16 as "reject". This page records what a survey of those
queues and databases found, so that the maintainer can decide the open questions, and
whether to build or adopt, from evidence. The model the candidates were compared with
is the one [`pachinko.allium`](../../docs/specs/pachinko.allium) specifies and
[Architecture](../../docs/explanation/architecture.md) summarises.

Nothing found reproduces that model. Every piece of it exists somewhere, and the part no
other system was found to have is one rule: a record replaced according to a rank its
publisher supplies, inside a pocket held under a lease. The main survey below was made on
2026-11-12 from documentation and, in three cases, source code; [Evidence for the width of
a rank](#evidence-for-the-width-of-a-rank) was added on 2026-12-05 from a separate reading
of primary documentation, specifications and two source files; [Evidence for how a pocket
is referenced](#evidence-for-how-a-pocket-is-referenced) was added on 2026-12-09 from
primary documentation, an OpenAPI specification and source code across five object stores;
and [Evidence for distributed tracing across queues and
brokers](#evidence-for-distributed-tracing-across-queues-and-brokers) was added on
2026-12-11 from primary specifications, official documentation, release notes and source
repositories across six standards and fifteen queues and brokers. No candidate was
installed or run, and every statement about a product is that product's documentation or
source as read on its stated date.

## How to read the evidence

Each claim about another system carries the grade of the reading behind it; this repository's own facts carry none and say so where they appear.

- **Three readers:** three independent verifiers voted on the claim against its source.
- **Second reader:** a separate reader, asked to refute the claim, re-read the cited
  source and the claim held.
- **One reader:** one reader fetched the official page and quoted it. Nobody checked the
  reading.
- **Source read:** added where the claim rests on source code and not on documentation.

Where no grade is given, a claim about another system is one reader's. "Not found" means the pages read are
silent; it does not mean the feature is absent. "Not verified" means a primary source
could not be reached or did not answer the question. A dash is a cell the survey left
blank.

This page uses the project's words for this queue: pocket, record, rank, supersede,
lease, consumer and publisher ([Terminology](../../docs/project/terminology.md)). Another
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
[Specifications](../../docs/explanation/specifications.md) explains. Items are one reader's unless marked.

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
([decision 0020](../../docs/decisions/0020-held-set-until-lease-ends.md)).

## Evidence for the width of a rank

[`pachinko.allium`](../../docs/specs/pachinko.allium) declares `rank` (on `Record.rank`,
`Record.held_rank`, `SupersededRecord.rank`, `DeadLetter.rank` and the `Publish` trigger)
as an unbounded `Integer`, while `libpachinko` stores a `Rank` in a signed 64-bit integer
(`i64`), the service carries it as a bare JSON number ([HTTP API](../../docs/reference/http-api.md)),
and the Python double holds it in an unbounded `int`. On 2026-11-24 the maintainer ruled
that the specification will bound a rank, after researching what comparable systems use
for a caller-supplied "higher wins" number and why; no bound is chosen until the
maintainer rules on the options below. Every entry in the table below was read on
2026-12-05 from primary documentation, specifications or source code (one reader unless
marked second reader; source reads are marked).

On 2026-12-05 the maintainer chose option A below, and T48 carries it through: the
specification's `valid_rank` bounds every rank to `-2^63` to `2^63 - 1`, and a rank
outside it is refused as `RankOutOfRange`
([decision 0025](../../docs/decisions/0025-caller-contract.md)). The evidence stays as read.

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

The four options below were laid out for the maintainer's ruling; on 2026-12-05 the
maintainer chose option A.

| Option | What it means for this queue (from repository facts and the sources above) |
| --- | --- |
| **A.** 64-bit signed (`-2^63` to `2^63 - 1`), bare JSON number as built | No Rust library or HTTP wire change; `pachinko.allium` gains a bound matching today's `Rank(i64)`, the Python double (currently unbounded `int`) adds enforcement of the signed 64-bit bound, and S019's four extreme values (`-2^63`, `-2^63 + 1`, `2^63 - 2`, `2^63 - 1`) become every implementation's boundary. Negative ranks stay valid. Matches the signed 64-bit width of Elasticsearch (non-negative), Cassandra and Kafka. A binary64 JSON client still silently loses precision on some ranks outside `[-(2^53 - 1), 2^53 - 1]` (for example `2^53 + 1` rounds to `2^53`), and packed unsigned 64-bit values with bit 63 set (such as an encodable MongoDB BSON Timestamp from 2038-01-19T03:14:08Z through 2106-02-07T06:28:15Z) do not fit. |
| **B.** 53-bit safe integers (`-(2^53 - 1)` to `2^53 - 1`, or `0` to `2^53 - 1`) | Every valid rank survives any IEEE 754 binary64 JSON client unchanged, matching RFC 8259 section 6's interoperable integer range (or its non-negative subset) and ECMA-262's `MIN_SAFE_INTEGER`..`MAX_SAFE_INTEGER`. Ranks the library accepts today become out of range — including S019's four values — so `Rank`, the service, the double, `docs/reference/http-api.md` and S019 all change to refuse out-of-range values (the refusal's name and validation boundary wait on the follow-up with T43). Whether negative ranks stay valid is part of the choice; disallowing them also invalidates S018 and `Rank`'s negative doctests. |
| **C.** 64-bit signed (`-2^63` to `2^63 - 1`), decimal string on the wire | The library (`Rank(i64)`) and specification bound match option A, and the Python double adds enforcement of the signed 64-bit bound, while the HTTP wire format follows ProtoJSON and etcd's gRPC gateway by carrying `rank` as a JSON decimal string. Avoids binary64 precision loss end to end when clients send and read decimal strings (if bare numbers remain accepted on input, a binary64 publisher intending `2^53 + 1` can still transmit `2^53` before the server sees it). Breaking change to the HTTP API: `PublishBody`, `BatchRow`, `RecordReply`, `LeaseRecordReply`, `docs/reference/http-api.md` and S019's wire driver all change. |
| **D.** Unsigned 64-bit (`0` to `2^64 - 1`) | Top-bit-set 64-bit values fit (including packed `uint64` timestamps like MongoDB's BSON Timestamp in 2038–2106, NATS stream sequences and PostgreSQL `pg_lsn`/`xid8`). Negative ranks — which `Rank`'s doctests, S018 and S019 use today — become invalid, so `Rank`, the HTTP types, the double, `docs/reference/http-api.md` and S018/S019 change. Leaves the JSON wire precision question of option A open unless paired with string encoding as in option C. |

## Evidence for how a pocket is referenced

While the caller contract ([decision 0025](../../docs/decisions/0025-caller-contract.md)) was being
settled, the maintainer left this note: "Maybe model pockets kind of like object storage?
At least in the way the are referenced. Let's consider the upsides and downsides." On
2026-12-09 the maintainer confirmed two readings to evaluate across Amazon S3, Google Cloud
Storage, MinIO, SeaweedFS and Garage, without moving any existing ruling: **reading 1a**,
in which the pocket is the container and the record is the object (today's two-level
shape), and **a pocket key as a folder path**, in which the pocket key carries a
`/`-delimited folder path (such as `my-bucket/2026/invoices`) and the record key is the
leaf (`receipt.pdf`) across publish, pull's batch and lease view, and ack or nack, with a
pull that names a folder noted only as a future possibility for topics or access control.
This queue is in memory, hands its records out under exclusive leases, consumes an acked
version when its lease ends (a newer version deferred behind it is then queued), and
excludes persistence and authentication
([Architecture](../../docs/explanation/architecture.md)); the comparison is with how an
object store refers to what it holds and with nothing else about one. Every store entry
below was read on 2026-12-09 (with SeaweedFS's `weed/command/s3.go` flag defaults read on
2026-12-10) from primary documentation, an OpenAPI specification or source code, with
nothing from an object store installed or run (one reader; source reads are marked).

### How this queue refers to a pocket, a record and a lease today

> **Historical snapshot (amended 2026-12-10 and 2026-12-15 by
> [decision 0030](../../docs/decisions/0030-record-names-and-put-route.md)).** The table and
> trade-offs in this section record the pre-T60 baseline probed on 2026-12-09 and
> 2026-12-10 for `.scratch/tickets/T53-pockets-as-object-storage.md`. Decision 0030 adopted
> slash-delimited record names (`valid_record_name`), `InvalidRecordName`, single publish
> at `PUT /records/{*name}` (replacing `PUT /pockets/{pocket_key}/records/{record_key}`)
> and `pocket_key` on `ack` and `nack`; see [HTTP API](../../docs/reference/http-api.md) for the
> current contract.

[`pachinko.allium`](../../docs/specs/pachinko.allium) and [HTTP API](../../docs/reference/http-api.md)
define the triggers, surfaces and wire routes; the table below summarises only how each
caller refers to a pocket, a record and a lease today, together with the edge cases
verified against the pinned routing and HTTP crates (`axum` 0.8.9, `matchit` 0.8.4, `http`
1.5.0, `hyper` 1.12.0) and `pachinko` (read from source and confirmed by running `pachinko`
at `1fe682d` on 2026-12-09 and the double's storage by running `double/` on 2026-12-10;
these are this repository's facts and carry no reader grade). The `queue` each trigger
takes first is its surface's context (`context queue: Queue`), so no caller names it.

| Reference | Specification ([`pachinko.allium`](../../docs/specs/pachinko.allium)) | Wire ([HTTP API](../../docs/reference/http-api.md)) and in-memory representations | Verified key bounds and `/` behaviour today |
| --- | --- | --- | --- |
| Publisher to a pocket and a record | `Publish(queue, pocket_key, record_key, rank, payload)` ([decision 0027](../../docs/decisions/0027-no-joining.md)). `Pocket.key: String` is unique in the deployment (`OnePocketPerKey`); `Record.key: String` is unique in its pocket (`OneRecordPerKeyPerPocket`). `PublishIntoNewPocket` creates a pocket on its first publish; no rule removes a pocket (`IdleHasNoRecords`, `ReviveIdlePocket`). No key length, alphabet or opacity rule is stated. | Single publish: `PUT /pockets/{pocket_key}/records/{record_key}` (percent-encoded path segments). Batch publish: `POST /records` with raw JSON strings `pocket_key` and `record_key` in each row. `libpachinko` stores `PocketKey(String)` in `BTreeMap<PocketKey, Pocket<R>>` and `RecordKey(String)` in `BTreeMap<RecordKey, Entry>`; the Python double stores `dict[str, Pocket]` and `dict[tuple[str, str], Record]`; the Quint model maps `pockets: str -> Pocket` and `records: (str, str) -> Record`. | `/` carries no structure (scenario S020 in [Testing](../../docs/reference/testing.md)). On `PUT`, `{pocket_key}` and `{record_key}` are single `matchit` path parameters: unencoded `/` inside either key answers an empty `404 Not Found`; `%2F` decodes to `/`; invalid UTF-8 percent-encoding answers `400 bad_request`; an empty `pocket_key` (`/pockets//records/k1`) matches `""` and answers `200`, whereas an empty `record_key` (`/pockets/p1/records/`) ends at the static `/records/` segment with nothing left for `{record_key}`, so no route matches and the answer is an empty `404 Not Found`; and `hyper` caps the HTTP/1.1 request target at 65,534 bytes (`414 URI Too Long` above 65,516 combined encoded key bytes). On `POST /records`, `""`, raw `/` and keys above 65,516 bytes succeed up to `--max-body-bytes` (16 MiB default; `413 body_too_large` above it). |
| Consumer to a pocket (batch and lease view) | A consumer never names a pocket: `Pull(queue, consumer, limit)` without a lease and with a `limit` of at least 1 claims `min_by(free, p => p.position)` (`PullClaimsFrontPocket`, [decision 0023](../../docs/decisions/0023-pocket-order.md)) and answers a `Batch` carrying the `pocket`, whose `key` names it, or finds no pocket when none is queued (`PullFindsNoPocket`); without a lease and with a `limit` below 1 it claims nothing (`PullClaimsNothing`, [decision 0025](../../docs/decisions/0025-caller-contract.md)); within a lease it draws from the held pocket (`PullWithinLease`). `Consuming` exposes `lease.pocket.key`. Nothing lists pockets or records (`Publishing` exposes nothing). | `POST /consumers/{consumer_id}/pull` returns `"pocket_key"` and the `"record_key"` of each record that pull handed out; `GET /consumers/{consumer_id}/lease` returns `"pocket_key"` and every held record's `"record_key"`; `no_pocket`, `nothing_claimed` and `204` carry neither. Neither `BTreeMap` key order in `libpachinko` is exposed outside `#[cfg(feature = "testing")]`. | Whatever string was published (including `""` or `"my-bucket/2026/invoices"`) round-trips unchanged in `"pocket_key"` and `"record_key"` (pull probed live; lease view by source read). |
| Consumer to its lease and a held record | `Ack(queue, consumer, lease, record_key)` and `Nack(queue, consumer, lease, record_key)`; `Renew` and `Release` take `(queue, consumer, lease)`. `ActionsNameTheirLease`, `HeldSetStableUntilLeaseEnds` and `NothingLostWhileHeld` fence the reference to the version handed out without naming `rank`. | `POST /leases/{lease_id}/ack`, `/nack`, `/renew` and `/release` carry `lease_id` in the path (since T50 merged at `0cfb2db`, a 36-character hyphenated lower-case UUIDv7, as [decision 0025](../../docs/decisions/0025-caller-contract.md) rules; a pull that answers a batch returns it and, since T50, so does `GET /consumers/{consumer_id}/lease`), and `/ack` and `/nack` carry `"record_key"` as a JSON string in the body. | Because `"record_key"` travels in the JSON body on `/ack` and `/nack`, both `""` and keys containing `/` or exceeding `PUT`'s 65,516-byte URI budget can be acked and nacked while the whole ack or nack body (`consumer_id` and the key included) stays within `--max-body-bytes` (empty-key ack probed live; source read: `SettleBody` and the router-wide body limit, not probed live for `/nack` or over-budget keys). |

### Reading 1a across the five object stores: container and key addressing

Each store below addresses an object by a container (`bucket`) and a key within it; none
of Amazon S3, Google Cloud Storage or MinIO creates a bucket implicitly on an object
write, SeaweedFS does by default for admin identities (`autoCreateBucket` defaults to
`true` in `weed s3`; `s3.go` notes the flag is also registered by `weed server`,
`weed filer` and `weed mini`, whose defaults were not read), and Garage's S3
documentation does not say; Amazon S3, MinIO and SeaweedFS (by default) refuse a standard
`DeleteBucket` on a bucket holding objects, Google Cloud Storage refuses `buckets.delete`
while live or noncurrent objects remain, and Garage documents the refusal for its Admin
API. Where a store has a versioning feature of its own, its documentation uses "version
ID" or "generation number" for a store-assigned identifier on a stored object, which is
unrelated to this queue's caller-supplied `rank`.

| Store | Address parts and uniqueness scope | How a bucket comes to exist and whether it can be removed | How the address travels in an HTTP request | Citation (read 2026-12-09) |
| --- | --- | --- | --- | --- |
| Amazon S3 | Bucket name + object key (plus optional version ID when S3 Versioning is enabled). General-purpose bucket names (3–63 chars of `a-z`, `0-9`, `.`, `-`) are unique across all AWS accounts in the partition's shared global namespace, or unique to one account and Region in an account-regional namespace (`<prefix>-<accountId>-<region>-an`); directory bucket names (`<base>--<zone-id>--x-s3`) are unique in their Availability Zone or Local Zone. Object keys are unique within a bucket. | Created explicitly via `CreateBucket` with an immutable name and Region. Removed via `DeleteBucket` only after all objects, object versions and delete markers (and in-progress multipart uploads in directory buckets) are deleted. | General-purpose buckets accept virtual-hosted-style (`https://bucket-name.s3.region-code.amazonaws.com/key-name`, where over HTTPS the wildcard certificate matches only bucket names without dots) and path-style (`https://s3.region-code.amazonaws.com/bucket-name/key-name`). Directory buckets require virtual-hosted-style on zonal data endpoints (`PutObject`) and path-style on regional control endpoints (`DeleteBucket`). | [What is Amazon S3?](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html), [General purpose bucket naming rules](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucketnamingrules.html), [Creating a bucket](https://docs.aws.amazon.com/AmazonS3/latest/userguide/create-bucket-overview.html), [Directory bucket naming rules](https://docs.aws.amazon.com/AmazonS3/latest/userguide/directory-bucket-naming-rules.html), [Virtual hosting](https://docs.aws.amazon.com/AmazonS3/latest/userguide/VirtualHosting.html), [`CreateBucket`](https://docs.aws.amazon.com/AmazonS3/latest/API/API_CreateBucket.html), [`DeleteBucket`](https://docs.aws.amazon.com/AmazonS3/latest/API/API_DeleteBucket.html), [`PutObject`](https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutObject.html) |
| Google Cloud Storage | Bucket name + object name (plus a store-assigned generation number identifying each immutable object replacement). Bucket names (3–63 chars of `a-z`, `0-9`, `-`, `_`, `.`; up to 222 chars with domain-verified dots; cannot nest) share one global namespace across all Cloud Storage users. Object names are unique per live object within a bucket. | Created explicitly (`POST /b?project=...` under `/storage/v1`) with an immutable name. Removed via `DELETE /storage/v1/b/bucket` only when the bucket has no live or noncurrent objects (soft-deleted objects and incomplete uploads do not block deletion; under a soft-delete policy the bucket is soft-deleted first). Recreating a deleted bucket name is eventually consistent and can return `404` for minutes. | JSON API carries bucket and percent-encoded object name in the path on object reads (`GET /storage/v1/b/BUCKET/o/OBJECT`; uploads go to `POST /upload/storage/v1/b/BUCKET/o`, whose path ends at `/o`), advising percent-encoding for `! # $ & ' ( ) * + , / : ; = ? @ [ ]` and space. XML API accepts virtual-hosted-style (`https://BUCKET_NAME.storage.googleapis.com/OBJECT_NAME`; virtual-hosted-style cannot address domain-named buckets) and path-style (`https://storage.googleapis.com/BUCKET_NAME/OBJECT_NAME`); gRPC is also supported. | [About buckets](https://docs.cloud.google.com/storage/docs/buckets), [About objects](https://docs.cloud.google.com/storage/docs/objects), [JSON API overview](https://docs.cloud.google.com/storage/docs/json_api/v1), [`Buckets: delete`](https://docs.cloud.google.com/storage/docs/json_api/v1/buckets/delete), [Request endpoints](https://docs.cloud.google.com/storage/docs/request-endpoints), [Consistency](https://docs.cloud.google.com/storage/docs/consistency), [Hierarchical namespace](https://docs.cloud.google.com/storage/docs/hns-overview) |
| MinIO | Bucket name + object name (plus version ID when bucket versioning is enabled). `IsValidBucketName` requires 3–63 chars of DNS labels (`a-z`, `0-9`, `-` not leading or trailing, `.` without empty labels or IPv4 form); AIStor's Thresholds and Limits page reserves `minio` and `aistor` (exact, case-sensitive) and `.minio.sys`; Community source refuses `.minio.sys` and its `minioReservedBucket` (commented as `'minio'`) outside `IsValidBucketName` (which returns `true` early for the `.minio.sys` prefix), in `isReservedOrInvalidBucket`, and names no `aistor`. Bucket names are unique in the deployment (`MakeVol` returns `errVolumeExists`), and object names are unique within a bucket. | Created explicitly via `PutBucket` (`MakeVol` creates the bucket directory across drives). Removed via `DeleteBucket` (`DeleteVol` calls `Remove(volumeDir)`, failing with `errVolumeNotEmpty` unless empty, or unless MinIO's non-S3 `x-minio-force-delete` header is authorised and object lock and active replication are off). | Supports path-style by default (`aistor.example.net/mybucket/<object>`, `/{bucket}/{object:.+}`) and virtual-host-style (`mybucket.aistor.example.net/<object>`, `{bucket:.+}.<domain>/{object:.+}`) when `MINIO_DOMAIN` is configured. | [Objects and Versioning](https://docs.min.io/aistor/administration/objects-and-versioning/), [Thresholds and Limits](https://docs.min.io/aistor/reference/aistor-server/thresholds/), [`api-router.go`](https://raw.githubusercontent.com/minio/minio/master/cmd/api-router.go) (source read), [`bucket-handlers.go`](https://raw.githubusercontent.com/minio/minio/master/cmd/bucket-handlers.go) (source read), [`object-api-utils.go`](https://raw.githubusercontent.com/minio/minio/master/cmd/object-api-utils.go) (source read), [`xl-storage.go`](https://raw.githubusercontent.com/minio/minio/master/cmd/xl-storage.go) (source read) |
| SeaweedFS | Bucket name + object key, bridged by `weed s3` onto `/buckets/<bucket_name>/<object>` in SeaweedFS Filer (`DefaultBucketsPath = "/buckets"`). `VerifyS3BucketName` requires 3–63 bytes of characters for which `unicode.IsLower` or `unicode.IsNumber` holds, plus `.` and `-` (so non-ASCII lower-case letters pass), starting and ending with a letter or number (no adjacent dots, IP form, leading `xn--`, trailing `-s3alias`, or reserved `filemeta`), unique under `/buckets`. Object keys are unique within a bucket. | Created explicitly via `CreateBucket` (`PutBucketHandler` creates `/buckets/<bucket>` exclusively), or implicitly on upload by an admin identity, since `AutoCreateBucket` defaults to on; each bucket maps to its own volume collection, whose volume growth pre-creates up to 7 volumes with a 30 GB size limit each by default (for `000` replication; not preallocated on disk by default). Removed via `DeleteBucket`, which checks `bucketHasUserObjects` and returns `ErrBucketNotEmpty` when non-empty (unless `AllowDeleteBucketNotEmpty` is set), then deletes `/buckets/<bucket>` and drops its collection unless that collection is shared with another bucket. | Always registers a path-style router (`/{bucket}` with `/{object:(?s).+}`), and when `-domainName` is set also registers virtual-host-style (`{bucket:.+}.<domain>/{object:(?s).+}`) or domain-specific path-style routers. | [Amazon S3 API](https://github.com/seaweedfs/seaweedfs/wiki/Amazon-S3-API), [Optimization for Many Small Buckets](https://github.com/seaweedfs/seaweedfs/wiki/Optimization-for-Many-Small-Buckets), [`s3.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/command/s3.go) (source read 2026-12-10), [`buckets.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3_constants/buckets.go) (source read), [`s3api_bucket.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3bucket/s3api_bucket.go) (source read), [`s3api_bucket_handlers.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3api_bucket_handlers.go) (source read), [`s3api_server.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3api_server.go) (source read) |
| Garage | Bucket (identified internally by a bucket ID and exposed on S3 through one or more aliases) + object key; S3 bucket versioning is not implemented. Global aliases are cluster-wide (with a documented `CreateBucket` race because Garage uses CRDTs rather than consensus), while local aliases are scoped to one access key so distinct users can hold separate buckets with the same name. `allow_punycode` defaults to `false`; exact S3 bucket-name character rules were not verified (source not read). | Created explicitly via S3 `CreateBucket`, the `garage` CLI, Admin API `/v2/CreateBucket`, or `--default-bucket` at startup; aliases can be added and removed without copying objects. Removed via S3 `DeleteBucket` (emptiness rule not stated in S3 docs) or Admin API `/v2/DeleteBucket` (which documents "A bucket cannot be deleted if it is not empty", HTTP `400`). | Path-style (`host.tld/bucket/key`) is always enabled; vhost-style (`bucket.host.tld/key`) is enabled alongside it when `root_domain` is set under `[s3_api]`. | [Features](https://garagehq.deuxfleurs.fr/documentation/reference-manual/features/), [S3 compatibility](https://garagehq.deuxfleurs.fr/documentation/reference-manual/s3-compatibility/), [Configuration](https://garagehq.deuxfleurs.fr/documentation/reference-manual/configuration/), [Known issues](https://garagehq.deuxfleurs.fr/documentation/reference-manual/known-issues/), [Quick Start](https://garagehq.deuxfleurs.fr/documentation/quick-start/), [Admin API v2 OpenAPI](https://garagehq.deuxfleurs.fr/api/garage-admin-v2.json) |

### A pocket key as a folder path across the five object stores: key rules, prefixes and multi-part `/` performance

All five stores place the `/` folder path inside the object key under a top-level bucket,
rather than in the bucket name; four split on whether `/` is only a character in a flat key
index (S3 general-purpose and GCS flat buckets, sorted by name) or creates real directory
entries per `/` level (S3 directory buckets, GCS HNS, MinIO, SeaweedFS). Garage documents
no `/`-level directory structure and one unsharded per-bucket index of all objects, but not
how a multi-segment key is stored or ordered, so it is placed on neither side.

| Store | Key type, length bound, empty key and character rules | Prefix and delimiter listing, order, paging and post-write visibility | How `/` is stored and what the source states about multi-part `/` key performance | Citation (read 2026-12-09) |
| --- | --- | --- | --- | --- |
| Amazon S3 | Unicode string, 1–1,024 UTF-8 bytes including prefixes and `/` (`PutObject` requires `Key` minimum length `1`, so an empty key is disallowed). Safe characters: `0-9`, `a-z`, `A-Z`, `! - _ . * ' ( )`; lists ASCII `0x00–0x1F` and `0x7F` (with `& $ @ = ; / : + , ?` and space) as characters that might require special handling (URL-encoding), and advises avoiding `\ { ^ } % ] " > [ ~ < #`, backtick, vertical bar (`\|`) and "non-printable ASCII characters (128–255 decimal characters)", as well as `.` or `..` segments (rejects `../` keys whose cumulative `..` count exceeds prior segments; `"soap"` is unsupported on virtual-hosted requests). | `ListObjectsV2` filters by `prefix`, rolls keys up to the next `delimiter` into `CommonPrefixes` (each counted toward `MaxKeys`), pages at up to 1,000 entries via `continuation-token` / `NextContinuationToken`, and sorts by UTF-8 byte order in general-purpose buckets. Directory buckets allow only `/` as `delimiter` (with `prefix` ending in `/`) and return unsorted results. Strong read-after-write and list consistency: a newly written or deleted key is immediately reflected in `LIST`. | General-purpose buckets use a flat data model with no subfolders (console folders are zero-byte keys ending in `/`): "Amazon S3 does not treat the forward slash (/) as a special character, and a prefix does not need to end in /, so organizing keys into folder-like paths does not by itself increase your request rate" (scaling to at least 3,500 write and 11,000 read requests/s per partitioned prefix). Directory buckets maintain an actual `/` directory hierarchy (`dir1/dir2/file1.txt` creates `dir1/` and `dir1/dir2/`) whose directories scale horizontally. | [Naming Amazon S3 objects](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-keys.html), [Organizing objects using prefixes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-prefixes.html), [Optimizing performance](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html), [Directory buckets overview](https://docs.aws.amazon.com/AmazonS3/latest/userguide/directory-buckets-overview.html), [What is Amazon S3?](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html), [Amazon S3 Strong Consistency](https://aws.amazon.com/s3/consistency/), [`ListObjectsV2`](https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListObjectsV2.html), [`PutObject`](https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutObject.html) |
| Google Cloud Storage | Valid Unicode string without CR or LF, not `.` or `..`, and not starting with `.well-known/acme-challenge/`. Flat-namespace buckets bound names to 1–1,024 UTF-8 bytes (empty key disallowed). Hierarchical-namespace (HNS) buckets bound the folder-name segment to 512 UTF-8 bytes (at most 50 nested folders, or 15 with an associated managed folder) and the base-name segment to 512 UTF-8 bytes. Advises against XML 1.0 control chars (`#x7F–#x84`, `#x86–#x9F`), `#`, `[ ] * ?`, `: " < >`, vertical bar (`\|`), and `./` or `../`. | `Objects: list` filters by `prefix` (plus optional `matchGlob`, `startOffset`, `endOffset`), rolls names after `delimiter` into `prefixes[]`, orders `items[]` "lexicographically by name" (the comparator for non-ASCII names is not stated), and pages via `maxResults` (recommended upper value 1,000 combined entries) and `pageToken` / `nextPageToken` (HNS also has `Folders: list`, up to 1,000 folders/page). Object (and bucket) listings are strongly consistent globally right after a write or delete; the same page also lists read-after-create, read-after-delete and listing consistency for folders and managed folders, without the word "global". | Flat buckets store `/` as part of the object name in a per-bucket lexicographical key index: "deeply nested, directory-like structures don't have the performance that a native filesystem has when listing deeply nested sub-directories", renaming a simulated folder copies and deletes every object non-atomically, and sequential or timestamp prefixes cause index-range contention or reset prefix autoscaling each time traffic shifts to a new time prefix. HNS buckets create real folder resources (up to 8x higher initial QPS and atomic metadata-only folder rename) and speed up single-folder `delimiter=/` listing, whereas recursive listing across a bucket or prefix "must traverse each folder and subfolder, similar to the `ls -r` command", slowing as folder count and empty folders grow. | [About objects](https://docs.cloud.google.com/storage/docs/objects), [Folder types](https://docs.cloud.google.com/storage/docs/folder-types), [Folders in HNS buckets](https://docs.cloud.google.com/storage/docs/folders-overview), [Hierarchical namespace](https://docs.cloud.google.com/storage/docs/hns-overview), [Optimize HNS performance](https://docs.cloud.google.com/storage/docs/hns-buckets-best-practices), [Request rate guidelines](https://docs.cloud.google.com/storage/docs/request-rate), [Consistency](https://docs.cloud.google.com/storage/docs/consistency), [`Objects: list`](https://docs.cloud.google.com/storage/docs/json_api/v1/objects/list) |
| MinIO | Valid UTF-8 up to 1,024 bytes in default safe mode or 4,096 bytes in `--object-naming=extended` mode, with each `/`-separated segment capped at 255 bytes. Empty keys are rejected (`IsValidObjectName` rejects `len == 0`; routes match `/{object:.+}`). In MinIO Community source (`object-api-utils.go`), safe-mode names reject NUL, `//`, a leading `/` (`ObjectNamePrefixAsSlash`) and `.` or `..` components; `IsValidObjectName` also rejects a trailing `/`, but `WalkDir` (`metacache-walk.go`) lists directory objects whose keys end in `/`, so that check does not rule out such keys; on Windows, safe-mode names also reject `\:*?"\|<>`; AIStor docs say names are "restricted primarily by the local operating system and filesystem", and AIStor's extended mode encodes leading, trailing and doubled `/` rather than rejecting them. | `ListObjectsV2` supports `prefix`, `delimiter`, `max-keys` (practical limit 1,000), `start-after` and `continuation-token`. `xlStorage.WalkDir` sorts entries with Go's `sort.Strings` (UTF-8 byte order). `PUT` returns success only after write quorum `K` (or `K+1` when parity `M = N/2`) acknowledges across all `N` erasure-set drives; an explicit prose statement on post-`PUT` `ListObjectsV2` visibility was not found on the pages read (`WalkDir` notes a concurrent `xl.meta` overwrite can hit `EOF` and be skipped). | In default safe mode, maps `/` segments onto POSIX directories on each erasure-set drive (a key ending in `/` is a directory object stored under a suffixed name and listed with its `/` restored; `<drive>/<bucket>/<object>/xl.meta`, recommending Linux XFS). In default safe mode, keys that collide with a parent or child prefix (`PUT a/b/1.txt` then `PUT a/b`, or the reverse) are documented as unsupported: both stay readable by `GET` or `HEAD`, but `LIST` at the collision returns an empty set, and neither source says the second `PUT` is refused (extended mode, which does not have this behaviour, encodes `/`, `//` and appends `◊` on disk). Docs warn that slower drives or networks "tend to exhibit poor performance in buckets or prefixes with a flat hierarchy of objects", recommending 10,000 objects per prefix on modest hardware (millions on enterprise hardware), while `WalkDir` traverses each `/` directory via `ListDir` (`readDir`) and reads `<entry>/xl.meta` on each drive. Any max `/` depth narrower than 1,024/4,096 bytes was not found. | [MinIO limits](https://raw.githubusercontent.com/minio/minio/master/docs/minio-limits.md), [Thresholds and Limits](https://docs.min.io/aistor/reference/aistor-server/thresholds/), [Objects and Versioning](https://docs.min.io/aistor/administration/objects-and-versioning/), [Extended Object Names](https://docs.min.io/aistor/reference/aistor-server/extended-name-mode/), [Erasure Coding](https://docs.min.io/aistor/operations/core-concepts/erasure-coding/), [`object-api-utils.go`](https://raw.githubusercontent.com/minio/minio/master/cmd/object-api-utils.go) (source read), [`bucket-listobjects-handlers.go`](https://raw.githubusercontent.com/minio/minio/master/cmd/bucket-listobjects-handlers.go) (source read), [`metacache-walk.go`](https://raw.githubusercontent.com/minio/minio/master/cmd/metacache-walk.go) (source read), [`xl-storage.go`](https://raw.githubusercontent.com/minio/minio/master/cmd/xl-storage.go) (source read) |
| SeaweedFS | Capped at `MaxS3ObjectKeyLength = 1024` bytes, plus per-segment `MaxFilenameLength` in `Filer.CreateEntry` (`ErrEntryNameTooLong` -> `ErrKeyTooLongError`). Empty keys do not match `/{object:(?s).+}`. By default `NormalizeObjectKey` rewrites `\` to `/` unless `allowBackslashInObjectKey` is set; `IsValidObjectKey` and `CreateEntry` reject NUL and `.` or `..` segments; and ordinary keys may coexist with longer keys beneath them: in current source the `PUT` handler retries a write that meets a directory as a prefix object (`MarkPrefixObject`), and `Filer.ensureParentDirectoryEntry` promotes an existing file to a directory when a child key arrives. The `Amazon-S3-API` wiki table still lists "Same path for both a file and a folder: No". `ErrExistingObjectIsFile` / `ErrExistingObjectIsDirectory` remain for the excluded cases: reserved directory names such as the multipart-uploads and `.versions` folders, and volume-verify keys in table buckets. | Implements `ListObjectsV2` with `prefix`, `delimiter`, `max-keys`, `start-after` and `continuation-token`, streaming entries in UTF-8 path/name order (`CommonPrefixes` are then re-sorted with `compareWithDelimiter`, which ranks a single-character delimiter below every other byte, so `foo/` precedes `foo+1/`, unlike UTF-8 byte order). The `Amazon-S3-API` wiki table states "Allows more than `/` as a delimiter: No", though `s3api_object_handlers_list.go` contains non-`/` delimiter handling (runtime behaviour was not tested). `CreateEntry` writes synchronously to `FilerStore`; a prose multi-filer post-`PUT` `ListObjectsV2` consistency statement was not found on the wiki pages read. | Stores each `/` level as a Filer directory under `/buckets/<bucket>/`. Four performance properties are documented or in source: (1) on a new write, `ensureParentDirectoryEntry` splits on `/` and looks up and inserts every missing parent directory row (empty folders are cleaned up asynchronously after deletes); (2) in `leveldb2`, `genKey` hashes `dirPath` to 16-byte MD5 + `fileName`, giving `O(log N)` point lookup (or `O(1)` in Redis) at any depth and contiguous single-directory scans, while delimiter-less recursive listing requires `RecursiveLister` or falls back to a directory walk; (3) in Cassandra and Redis2 stores, normal directories partition by directory (`<directory, name>` or one sorted set; Redis3 spreads a directory's children across multiple entries), overloading a node/key at extreme child counts unless `superLargeDirectories` is set, which in Cassandra partitions by `<full_path>` and in Redis stops storing the folder's child-name set; either way, listing that folder is unsupported; and (4) directory rename is `O(N)` metadata updates without moving volume blobs, and key prefixes (`tenant1/`) avoid per-bucket volume-collection overhead. | [Amazon S3 API](https://github.com/seaweedfs/seaweedfs/wiki/Amazon-S3-API), [Directories and Files](https://github.com/seaweedfs/seaweedfs/wiki/Directories-and-Files), [Filer Stores](https://github.com/seaweedfs/seaweedfs/wiki/Filer-Stores), [Super Large Directories](https://github.com/seaweedfs/seaweedfs/wiki/Super-Large-Directories), [Optimization for Many Small Buckets](https://github.com/seaweedfs/seaweedfs/wiki/Optimization-for-Many-Small-Buckets), [`header.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3_constants/header.go) (source read), [`s3api_object_handlers_put.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3api_object_handlers_put.go) (source read), [`s3api_object_handlers_list.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3api_object_handlers_list.go) (source read), [`s3api_object_handlers_list_recursive.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3api_object_handlers_list_recursive.go) (source read), [`filer.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/filer/filer.go) (source read), [`filer_list_recursive.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/filer/filer_list_recursive.go) (source read), [`leveldb2_store.go`](https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/filer/leveldb2/leveldb2_store.go) (source read) |
| Garage | Under the default `db_engine = "lmdb"`, LMDB's 511-byte key cap limits S3 object keys to **479 bytes** (`db_engine = "sqlite"` is documented as not having LMDB's issues; experimental `"fjall"`'s key limit is not stated). Whether an empty object key is rejected and whether any character is restricted beyond HTTP path encoding were not verified (not stated in the docs read; the executor's fetch of `git.deuxfleurs.fr` on 2026-12-09 returned an anti-bot proof-of-work challenge, so Garage's source was not read). | `ListObjectsV2` and `ListObjects` are implemented. In default `consistency_mode = "consistent"`, read and write quorums guarantee read-after-write consistency; whether that guarantee covers `ListObjectsV2` immediately after `PutObject`, as well as `ListObjectsV2`'s result ordering, `max-keys` cap, `delimiter` handling and `continuation-token` format, were not verified for the same reason. | Explicitly lists "POSIX/Filesystem compatibility: we do not aim at being POSIX compatible or to emulate any kind of filesystem" as a non-goal. Garage documents no `/`-level directory structure (how a multi-segment key is stored internally was not verified); its known-issues page describes one unsharded object metadata index per bucket across `$replication_factor` nodes ("For each bucket, the first metadata layer that contains an index of all objects is not sharded"). The page says of that index "Currently, we have no report of this being an issue in practice" and advises dividing a dataset across multiple buckets using a client-side sharding strategy (at least as many buckets as cluster nodes). A separate known-issues entry, "Metadata performance issues with many objects", links two reports of degraded performance at about 10 million objects (#851's title says one bucket; #1222's title gives no bucket count, and its body was not read because `git.deuxfleurs.fr` answered with an anti-bot challenge), with no documented threshold. | [Goals and use cases](https://garagehq.deuxfleurs.fr/documentation/design/goals/), [Configuration](https://garagehq.deuxfleurs.fr/documentation/reference-manual/configuration/), [S3 compatibility](https://garagehq.deuxfleurs.fr/documentation/reference-manual/s3-compatibility/), [Internals](https://garagehq.deuxfleurs.fr/documentation/design/internals/), [Known issues](https://garagehq.deuxfleurs.fr/documentation/reference-manual/known-issues/) |

### Upsides and downsides of the confirmed readings

Neither reading below is adopted here, and no bounding ruling has moved; the trade-offs
rest on the repository facts and the 2026-12-09 sources above and are recorded for the
maintainer's ruling.

**Reading 1a: the pocket as the container and the record as the object (today's two-level shape).**

- **Upsides:**
  - *Already matches the two-part address of all five stores without a level above the
    pocket.* `PUT /pockets/{pocket_key}/records/{record_key}` ([HTTP API](../../docs/reference/http-api.md)),
    `OnePocketPerKey` + `OneRecordPerKeyPerPocket` ([`pachinko.allium`](../../docs/specs/pachinko.allium))
    and the Quint model's `pockets: str -> Pocket` and `records: (str, str) -> Record`
    already split addressing into `(pocket_key, record_key)`, matching the `(bucket, key)`
    pair in Amazon S3, Google Cloud Storage, MinIO, SeaweedFS and Garage while keeping the
    module's `"Topics: a deployment is one queue"` exclusion and
    [decision 0023](../../docs/decisions/0023-pocket-order.md)'s single `Pocket.position` order
    intact.
  - *Implicit pocket creation and idle retention avoid bucket lifecycle states and races.*
    Amazon S3, Google Cloud Storage and MinIO create a bucket only by an explicit act
    (`CreateBucket` / `buckets.insert`). Garage documents only explicit paths (S3
    `CreateBucket`, its CLI, Admin API or `--default-bucket`) and does not say whether an
    S3 write to a missing bucket creates one. SeaweedFS auto-creates on upload for admin
    identities by default. Standard `DeleteBucket` / `buckets.delete`
    refuses deletion of a bucket that still holds live objects (Google Cloud Storage refuses
    live or noncurrent objects while ignoring soft-deleted objects and incomplete uploads;
    SeaweedFS can be configured to allow non-empty deletion; Garage documents the emptiness
    refusal only for its Admin API), bringing `NoSuchBucket` and `BucketNotEmpty` states,
    Garage's consensus-free `CreateBucket` race, Google Cloud Storage's multi-minute
    bucket-recreation propagation window, and SeaweedFS's per-bucket volume-collection
    allocation. `PublishIntoNewPocket`, `IdleHasNoRecords` and `ReviveIdlePocket`
    ([`pachinko.allium`](../../docs/specs/pachinko.allium)) avoid a separate container-lifecycle API
    altogether.
- **Downsides:**
  - *Bucket-style naming rules on `pocket_key` would break opaque caller keys and S020.*
    Amazon S3 general-purpose buckets and MinIO (`IsValidBucketName`) restrict bucket names
    to 3–63 lower-case ASCII letters, digits, dots and hyphens, SeaweedFS
    (`VerifyS3BucketName`) to 3–63 bytes of Unicode lower-case letters and numbers, dots and
    hyphens, and Google Cloud Storage restricts bucket names to 3–63 (or 222 dotted)
    lower-case ASCII characters with underscores and no spaces or `/`. Adopting bucket
    character rules for `pocket_key` would reject keys with spaces and `/` (and, in the
    ASCII-only stores, non-ASCII UTF-8) that scenario S020
    ([Testing](../../docs/reference/testing.md)) and `PocketKey::new` guarantee today.
  - *Store words collide with the domain vocabulary.* "Bucket" and "object" are not in
    [Terminology](../../docs/project/terminology.md), and every versioned store read uses
    "version" or "generation" for a store-assigned object identifier where
    [`pachinko.allium`](../../docs/specs/pachinko.allium) defines a version as one publish of a
    key ordered by a caller-supplied `rank`.

**A pocket key as a folder path: `pocket_key` carries `my-bucket/2026/invoices` and `record_key` carries `receipt.pdf` (publish, pull's batch and lease view, and ack/nack now; folder-named pull noted only as future).**

- **Upsides:**
  - *Works across publish, pull and ack/nack today with no change to triggers, lease
    fencing or the pocket order.* Because `PocketKey` and `RecordKey` treat `/` as an
    ordinary character (scenario S020 in [Testing](../../docs/reference/testing.md)), publishing
    `pocket_key = "my-bucket/2026/invoices"` and `record_key = "receipt.pdf"` via `PUT`
    (with `%2F`) or `POST /records` (raw `/`), receiving `"pocket_key":
    "my-bucket/2026/invoices"` on `POST /consumers/{consumer_id}/pull` and
    `GET /consumers/{consumer_id}/lease`, and settling `"record_key": "receipt.pdf"` on
    `POST /leases/{lease_id}/ack` and `/nack` all work today, and the reading leaves one
    lease per folder-path pocket, [decision 0023](../../docs/decisions/0023-pocket-order.md)'s
    single pocket order and [decision 0025](../../docs/decisions/0025-caller-contract.md)'s ruled
    answers (T50's lease ids and T51's answers have landed; T52 has not) as they are.
  - *Flat in-memory map avoids the directory-tree and filesystem penalties documented in
    MinIO, SeaweedFS and GCS HNS.* `libpachinko` indexes pockets in one flat
    `BTreeMap<PocketKey, Pocket<R>>` and the double in `dict[str, Pocket]`, treating `/`
    as uninterpreted bytes the way Amazon S3 general-purpose buckets and Google Cloud
    Storage flat buckets do. Unlike MinIO in default safe mode and SeaweedFS — where `/`
    creates real POSIX or Filer directories (MinIO in default safe mode leaves a key `a/b`
    beside `a/b/c` unsupported, keeping both readable by `GET` or `HEAD` while `LIST` at the
    collision returns an empty set), caps each `/` segment at 255 bytes in MinIO (or
    `MaxFilenameLength` in SeaweedFS), and in SeaweedFS looks up and inserts every missing
    parent directory row on write (`Filer.ensureParentDirectoryEntry`) — pockets named `my-bucket/2026` and
    `my-bucket/2026/invoices` coexist in `libpachinko` with `O(log P)` string-key lookup
    and zero parent-directory writes or empty-folder cleanups. It also avoids SeaweedFS's
    per-bucket volume-collection cost, where SeaweedFS recommends `/` key prefixes over
    many separate buckets.
  - *Contiguous UTF-8 key order in `BTreeMap` if a future ticket ever adds prefix-scoped
    features (future only).* `queue/pockets.rs` already holds `by_key:
    BTreeMap<PocketKey, Pocket<R>>` in UTF-8 byte order — the order Amazon S3
    general-purpose buckets document (UTF-8 bytes) and MinIO's per-drive `WalkDir` uses
    (`sort.Strings`); Google Cloud Storage says only "lexicographically by name" and does
    not state its comparator for non-ASCII names — so
    pockets sharing a normalized folder prefix ending in `/` sit in one contiguous map
    range if a later design ever builds prefix-scoped topics, access control (where Google
    Cloud Storage, for example, attaches IAM policies to managed folder prefixes) or a
    folder-scoped pull.
  - *Stating key opacity and bounds in the specification would close today's wire
    inconsistencies (optional).* [`pachinko.allium`](../../docs/specs/pachinko.allium) currently
    leaves `key: String` unbounded while `PUT` rejects an empty `record_key` with an empty
    `404` and keys over 65,516 combined encoded bytes with `414 URI Too Long`, even though
    `POST /records`, `double/` and `libpachinko` accept both. Specifying non-empty UTF-8
    keys and an explicit byte bound (as Amazon S3, Google Cloud Storage flat buckets and
    MinIO safe mode do at 1–1,024 UTF-8 bytes, and SeaweedFS does with a non-empty route
    and a 1,024-byte cap, though no UTF-8 check on `PUT` was found in its source) would
    give the specification, `crates/` and `double/` one boundary.
- **Downsides:**
  - *HTTP `PUT` requires `%2F` where Amazon S3's, MinIO's and SeaweedFS's object routes take
    the key as a trailing path that spans `/`.* Amazon S3's `PutObject` syntax is
    `PUT /Key+`, and MinIO (`/{object:.+}`) and SeaweedFS (`/{object:(?s).+}`) route the
    object key as a trailing pattern that matches across `/`; Garage documents the
    path-style form `host.tld/bucket/key` without saying whether `/` in a key is encoded;
    Google Cloud Storage's request-endpoints page says `/` in an object name "should" be
    encoded for compatibility across its tools, for either API. In
    `PUT /pockets/{pocket_key}/records/{record_key}`, `{pocket_key}` sits ahead of
    `/records/{record_key}` (`matchit` splits single-segment parameters on raw `/` and
    forbids non-trailing catch-all parameters), so an unencoded
    `PUT /pockets/my-bucket/2026/invoices/records/receipt.pdf` fails with an empty
    `404 Not Found`, while `POST /records` takes raw `"/"` in JSON. Every `%2F` also spends
    3 bytes of `hyper`'s 65,534-byte `PUT` URI cap.
  - *Shifts the folder path from the item key onto the container key, multiplying permanent
    idle pockets if paths are fine-grained.* In all five stores read, the container is only
    the top-level bucket (`my-bucket`) and the folder path lives in the object key
    (`2026/invoices/receipt.pdf`); putting `my-bucket/2026/invoices` in `pocket_key` moves
    the folder hierarchy onto the unit of exclusive lease and fairness. Callers must agree
    on the split (`("a/b", "c")` and `("a", "b/c")` are distinct pockets and leases),
    unnormalized slashes (`/a`, `a/`, `a//b`, `./`, `../`) create distinct keys unless
    rules like those in S3, GCS, MinIO or SeaweedFS are added, and because no rule removes
    an `idle` pocket ([`pachinko.allium`](../../docs/specs/pachinko.allium)), time-partitioned
    folder-path pockets (such as per-day or per-hour paths) accumulate in memory for the
    life of the deployment.
  - *A new key bound refuses keys accepted today (optional).* Rejecting empty keys or keys
    over a byte cap (whether 1,024 bytes as in S3, GCS flat buckets, MinIO safe mode and
    SeaweedFS, 4,096 bytes as in MinIO extended mode, or 479 bytes as in Garage on LMDB)
    narrows `PocketKey::new` and `RecordKey::new` ("from any string"). If the bound is
    stated in the specification, the `RankOutOfRange` precedent in
    [decision 0025](../../docs/decisions/0025-caller-contract.md) suggests a named refusal beside
    the six it names; a wire-only length check would fall on the transport's side of 0025's
    line (`400 bad_request`). 0025 does not rule on keys.
  - *A future folder-named pull or prefix listing would collide with existing rulings and
    the position index (future only).* Letting `Pull` name a folder prefix would meet the
    module's `"Topics: a deployment is one queue; separate concerns run separate
    deployments"` exclusion and would require a per-prefix index, a scan of
    `order: BTreeSet<(Position, PocketKey)>` (ordered by `Position` first under
    [decision 0023](../../docs/decisions/0023-pocket-order.md)), or a scan of the prefix's
    `by_key` range for its queued pocket with the smallest `Pocket.position` (a leased
    pocket keeps its position); and any prefix listing or
    prefix-scoped access control meets [Architecture](../../docs/explanation/architecture.md)'s
    exclusion of authentication, where listing exposes keys across callers.

## Evidence for distributed tracing across queues and brokers

On 2026-12-10 the maintainer asked how distributed traces should travel from a publishing
service, through this queue, to a consuming service, and whether OpenTelemetry
instrumentation is treated as a first-class built-in feature across comparable queues and
brokers. Today [`pachinko.allium`](../../docs/specs/pachinko.allium) gives a record no header or
metadata field (beside its key, rank and opaque payload it holds only queue state), and the
service extracts no trace header and emits no spans. Every standard and system below was read on
2026-12-11 from primary specifications, official documentation, release notes or source
repositories (each row's grade marks one or second reader and whether source code was
read), with nothing installed or run from any surveyed system.

### Standards and specifications

Standards below are summarised by maturity and key rules bearing on this queue; they are
not assigned the queue and broker categories `(a)`–`(f)`.

| Standard | Status as read (2026-12-11) | Key rules bearing on this queue | Citation (read 2026-12-11) | Grade |
| --- | --- | --- | --- | --- |
| W3C Trace Context | Level 1: W3C Recommendation (2021-11-23); Level 2: Candidate Recommendation Draft (2024-03-28) | A version `00` `traceparent` is a 55-character lowercase hex string (`version-trace_id-parent_id-trace_flags`; later versions may append fields, Section 3.2.4; version `ff` forbidden; all-zero `trace-id` and `parent-id` forbidden). If `traceparent` is invalid or absent, vendors MUST ignore `traceparent` and MUST NOT parse `tracestate` (which MUST be discarded without `traceparent`); invalid `tracestate` MUST NOT affect `traceparent`. `tracestate` allows up to 32 entries (256-char keys and values); vendors SHOULD propagate at least 512 chars and MUST truncate whole entries, SHOULD remove entries over 128 chars first and then from the right, and MAY (highly discouraged) use other truncation strategies. Level 2 adds `random-trace-id` (`0x02`) and forbids non-tracing properties in `tracestate`. Forwarding without mutating `traceparent` MUST leave `tracestate` unchanged. Section 3.2.2.5 and Section 7.2 warn that `trace-flags` are recommendations and naively honouring `sampled=1` on a public API invites Denial of Service, trace-id collisions and billing amplification. | [W3C Trace Context](https://www.w3.org/TR/trace-context/), [W3C Trace Context Level 2](https://www.w3.org/TR/trace-context-2/) | Second reader |
| W3C Baggage | W3C Candidate Recommendation Snapshot (2024-05-30) | Independent of Trace Context; propagates application-defined key-value pairs (optional `;property` metadata) in lowercase `baggage` headers (ASCII token keys, percent-encoded values). Platforms MUST propagate all members up to 64 list-members and 8,192 bytes combined across all `baggage` headers, and MUST NOT propagate partial list-members. Sections 4.1 and 5.1 state baggage is intended within the same trust boundary, may carry user-identifiable or confidential data, and should be stripped or kept free of sensitive information across trust boundaries. | [W3C Baggage](https://www.w3.org/TR/baggage/) | One reader |
| W3C Trace Context AMQP | Abandoned W3C-internal draft (`04 November 2025`: "This document was abandoned. DO NOT USE.") | Carries no normative standing. Historically proposed binary `traceparent` and single-property string `tracestate` in immutable AMQP 1.0 `application-properties` for publisher origin, with intermediary overrides in `message-annotations` (readers check `message-annotations` first, then `application-properties`). Noted long-lived stored messages raise stricter privacy requirements than in-flight exemptions, and left read-operation tracing and batching unstandardised. | [W3C Trace Context: AMQP protocol](https://w3c.github.io/trace-context-amqp/) | One reader |
| W3C Trace Context MQTT | Abandoned W3C-internal draft (`04 November 2025`: "This document was abandoned. DO NOT USE.") | Carries no normative standing. Historically proposed lowercase `traceparent` and `tracestate` in MQTT v5.0 User Properties, with a non-normative MQTT v3 recommendation placing both fields on the outermost JSON object. | [W3C Trace Context: MQTT protocol](https://w3c.github.io/trace-context-mqtt/) | One reader |
| OpenTelemetry messaging semantic conventions | Semantic conventions: Development; Trace SDK limits and sampler defaults: Stable (except where noted) | Separates transport-layer tracing from the message *creation context*, which the producer attaches (ideally immutable to intermediaries) to correlate producers with consumers. Defines five operations and span kinds: `create` (`PRODUCER`, single message for batch origin), `send` (`PRODUCER` if its context is the creation context, otherwise `CLIENT`), `receive` (`CLIENT`), `process` (`CONSUMER`) and `settle` (`CLIENT`). `send` SHOULD link to the creation context it injected (from a `create` span or a custom context), `receive` SHOULD link to each message's creation context, `process` links to it by default, and `settle` MAY link to it (using creation context as the parent of `process` is NOT RECOMMENDED by default inside another span). Varying per-message batch attributes SHOULD sit on the span links. Trace SDK defines `LinkCountLimit (Default=128)` (`OTEL_SPAN_LINK_COUNT_LIMIT=128`), `AttributePerLinkCountLimit (Default=128)` and default sampler `ParentBased(root=AlwaysOn)`, logging at most once per span when links are discarded. | [OpenTelemetry messaging spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/), [OpenTelemetry Trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/), [SDK environment variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/) | Second reader |
| CloudEvents distributed-tracing extension | Unversioned optional extension ("no official standing and might be changed, or removed, at any time") | Defines `traceparent` (required non-empty string when used) and `tracestate` (optional string). Explicitly separates origin from transport hops: it "is not intended to replace the protocol specific headers for tracing" and in multi-hop transmission "MUST carry the trace information of the starting trace of the transmission" rather than per-hop context. HTTP binary content mode maps attributes with a `ce-` prefix (`ce-traceparent` alongside HTTP `traceparent`); structured and batched content modes place them in the chosen event format's envelope (JSON in the JSON format, which implementations of structured mode must support; other formats are allowed). | [Distributed Tracing extension](https://github.com/cloudevents/spec/blob/main/cloudevents/extensions/distributed-tracing.md), [Extensions README](https://github.com/cloudevents/spec/blob/main/cloudevents/extensions/README.md), [HTTP protocol binding](https://github.com/cloudevents/spec/blob/main/cloudevents/bindings/http-protocol-binding.md) | Second reader |

### Queues and brokers

Each queue and broker below is classified against six pre-defined categories (applied only
to queue and broker rows, never to standards):

- **(a)** carrier only: a generic carrier exists (headers, attributes or metadata map),
  with no official span emission of any kind (mutually exclusive with `(b)`, `(c)`, `(d)`
  and `(f)`; may appear alongside `(e)`);
- **(b)** official client instrumentation emitting OpenTelemetry spans or using the
  OpenTelemetry API, opt-in;
- **(c)** official client instrumentation emitting OpenTelemetry spans or using the
  OpenTelemetry API, on by default;
- **(d)** the broker or server itself emits OpenTelemetry spans or uses the OpenTelemetry
  API;
- **(e)** a separate contrib or community OpenTelemetry integration;
- **(f)** native or vendor tracing that is not OpenTelemetry, counted apart.

Paid or Pro editions are included where primary documentation distinguishes their tracing
or observability features.

| System | Where context travels | Who creates spans | Category | Official tracing arrival and default state | Citation (read 2026-12-11) | Grade |
| --- | --- | --- | --- | --- | --- | --- |
| Apache Kafka | Per-record `Headers` (`key: String`, `value: byte[]`; order preserved on produce and consume). Per-record header retention during log compaction was not found on the message-format page read. | Separate contrib instrumentation (for example `opentelemetry-kafka-clients-2.6`). No distributed trace span emission by the broker or official Java client was found (a code search of `apache/kafka` on 2026-12-11 found `0` `traceparent` matches; it also matched `io.opentelemetry.proto`, whose use there was not established from a source cited here). | (a) + (e) | The message-format page says record batches replaced message sets in Kafka `0.11` ("Prior to Kafka 0.11, messages were transferred and stored in message sets") but does not name the release that added headers; the `0.11.0.0` tag is dated 2017-06-28. No official OTel trace span emission found. | [Message format 4.3](https://kafka.apache.org/43/implementation/message-format/), [Kafka 0.11.0.0 tag](https://github.com/apache/kafka/releases/tag/0.11.0.0), [OTel Kafka clients 2.6 README](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/kafka/kafka-clients/kafka-clients-2.6/library/README.md) | One reader |
| RabbitMQ (AMQP 0-9-1) | AMQP 0-9-1 `BasicProperties.headers` map. | Official `.NET` client (`RabbitMQ.Client.OpenTelemetry` via `ActivitySource`, opt-in); official Java client (`MicrometerObservationCollector`, opt-in Micrometer Observation API bridging to OTel/Brave); separate contrib (`opentelemetry-java-instrumentation` `rabbitmq-2.7`). No broker OTel span emission was found (a code search of `rabbitmq/rabbitmq-server` found `0` `opentelemetry`/`traceparent` matches; Firehose and `rabbitmq_tracing` are opt-in wire-tap debugging copies, not spans). | (b) + (e) + (f) | Official Java Micrometer Observation in `rabbitmq-java-client` `v5.19.0` (2023-09-27, opt-in); official `.NET` OTel `ActivitySource` in `rabbitmq-dotnet-client` `v7.0.0` (2024-11-06, opt-in). Neither is on by default. | [RabbitMQ .NET OTel README](https://github.com/rabbitmq/rabbitmq-dotnet-client/blob/main/projects/RabbitMQ.Client.OpenTelemetry/README.md), [RabbitMQ .NET v7.0.0](https://github.com/rabbitmq/rabbitmq-dotnet-client/releases/tag/v7.0.0), [RabbitMQ Java v5.19.0](https://github.com/rabbitmq/rabbitmq-java-client/releases/tag/v5.19.0), [`MicrometerObservationCollector.java`](https://github.com/rabbitmq/rabbitmq-java-client/blob/main/src/main/java/com/rabbitmq/client/observation/micrometer/MicrometerObservationCollector.java), [Firehose Tracer](https://www.rabbitmq.com/docs/firehose), [OTel RabbitMQ 2.7 README](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/rabbitmq-2.7/README.md) | Second reader, source read |
| RabbitMQ (AMQP 1.0) | AMQP 1.0 `message-annotations` prefixed `x-opt-` (`Utils.annotationKey` in `rabbitmq-amqp-java-client`). | Official Java AMQP 1.0 client (`MicrometerObservationCollector`, opt-in; defaults to `NO_OP_OBSERVATION_COLLECTOR`). No `ActivitySource` was found in `rabbitmq-amqp-dotnet-client`, and no broker OTel span emission was found (code searches, 2026-12-11). Separate OTel contrib instrumentation `(e)` for RabbitMQ's AMQP 1.0 clients was not verified. | (f) | Official Java AMQP 1.0 client `MicrometerObservationCollector` present in current source; the release that introduced it was not verified (`v0.1.0` 2024-09-23 and GA `v1.0.0` 2026-04-22 on the releases index), opt-in (off by default). | [`PublishContext.java`](https://github.com/rabbitmq/rabbitmq-amqp-java-client/blob/main/src/main/java/com/rabbitmq/client/amqp/observation/micrometer/PublishContext.java), [`Utils.java`](https://github.com/rabbitmq/rabbitmq-amqp-java-client/blob/main/src/main/java/com/rabbitmq/client/amqp/observation/micrometer/Utils.java), [`AmqpEnvironmentBuilder.java`](https://github.com/rabbitmq/rabbitmq-amqp-java-client/blob/main/src/main/java/com/rabbitmq/client/amqp/impl/AmqpEnvironmentBuilder.java), [AMQP Java releases](https://github.com/rabbitmq/rabbitmq-amqp-java-client/releases) | Second reader, source read |
| NATS JetStream | NATS message headers (`traceparent`, `Nats-Trace-Dest`). Since `nats-server` `v2.14.0`, server message tracing no longer mutates `traceparent`. | Server emits native JSON Trace Events to a destination subject (`ADR-41`, opt-in via `Nats-Trace-Dest` or account `msg_trace` reacting to `traceparent` sampled bit, not OTel). Official `.NET` client (`NATS.Client.OpenTelemetry`, opt-in) emits OTel spans; the `.NET` client's context propagation was not verified on the pages read; no OTel span emission was found in `nats.go` or `nats.java` (code searches, `0` matches); separate contrib `opentelemetry-nats-2.17` instruments `nats.java`. | (b) + (e) + (f) | Server native tracing in `nats-server` `v2.11.0` (2025-03-19, opt-in; `v2.14.0` stopped mutating `traceparent`, release date not verified); official `.NET` OTel package stable in `nats.net` `v3.0.0` (2026-07-10, opt-in; an earlier experimental ActivitySource, not dated from a cited source). | [NATS ADR-41](https://github.com/nats-io/nats-architecture-and-design/blob/main/adr/ADR-41.md), [nats-server v2.11.0](https://github.com/nats-io/nats-server/releases/tag/v2.11.0), [Upgrade to NATS 2.14](https://docs.nats.io/release-notes/upgrade-to-2.14), [nats.net v3.0.0](https://github.com/nats-io/nats.net/releases/tag/v3.0.0), [OTel NATS 2.17 README](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/nats/nats-2.17/library/README.md) | One reader |
| AWS SQS | User `MessageAttributes` (max 10, counted in 1 MiB message limit) and `MessageSystemAttributes` (`AWSTraceHeader`, the sole supported system attribute, excluded from size and attribute quotas; overrides HTTP `X-Amzn-Trace-Id` when both are set). | SQS itself propagates `AWSTraceHeader` passively (non-Lambda consumers must request `"AWSTraceHeader"` on `ReceiveMessage`). AWS X-Ray SDKs emit vendor traces; separate contrib/ADOT (`opentelemetry-aws-sdk-2.2`) emits OTel spans and when X-Ray propagation is enabled and the AWS SDK version supports per-entry message system attributes, writes per-entry `AWSTraceHeader` on `SendMessageBatch` separately from the shared HTTP header. | (e) + (f) | Linked SQS X-Ray traces documented 2022-11-20 (X-Ray W3C trace IDs 2023-10-25; OTLP endpoint 2024-11-21); AWS's X-Ray document history carries an end-of-support notice dated 2025-11-26 (support ends 2027-02-25) and a support-timeline entry stating maintenance mode from 2026-02-25, recommending migration to OTel. Opt-in. | [SQS `SendMessage`](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/APIReference/API_SendMessage.html), [SQS and AWS X-Ray](https://docs.aws.amazon.com/xray/latest/devguide/xray-services-sqs.html), [AWS X-Ray document history](https://docs.aws.amazon.com/xray/latest/devguide/document-history.html), [OTel AWS SDK 2.2 README](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/aws-sdk/aws-sdk-2.2/library/README.md) | One reader |
| AWS SNS | X-Ray trace context passed through to SQS, Lambda, Firehose and HTTP(S) subscriptions when the caller is already traced, even with active tracing off; user `MessageAttributes` carry trace context only where an integration injects it (the contrib supports `SNS.Publish`, not `SNS.PublishBatch`). | SNS service itself emits AWS X-Ray segments when opt-in Active Tracing (`TracingConfig: Active`) is set per topic and the topic is permitted to call X-Ray (the console attempts to add that permission; with the CLI it is configured by resource policy) (vendor X-Ray, not OTel). Separate contrib/ADOT (`opentelemetry-aws-sdk-2.2`) emits OTel spans and supports optional message-attribute injection on `SNS.Publish`. | (e) + (f) | SNS Active Tracing documented 2023-02-08 (opt-in per topic); same AWS X-Ray SDK/Daemon deprecation timeline (end-of-support notice 2025-11-26 for 2027-02-25; maintenance mode from 2026-02-25; recommending OTel). | [Active tracing in Amazon SNS](https://docs.aws.amazon.com/sns/latest/dg/sns-active-tracing.html), [AWS X-Ray document history](https://docs.aws.amazon.com/xray/latest/devguide/document-history.html), [OTel AWS SDK 2.2 README](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/aws-sdk/aws-sdk-2.2/library/README.md) | One reader |
| Google Cloud Pub/Sub | `PubsubMessage.attributes` map using `googclient_` prefix (`googclient_traceparent`, `googclient_tracestate`) injected via W3C `TraceContext` in the Go client (`trace.go`); the Java client's carrier was not verified. | The official Go client emits opt-in experimental OpenTelemetry publish and subscribe spans (`EnableOpenTelemetryTracing` defaults to `false`); the official Java client added Publisher and Subscriber tracing in `v1.133.0` (its default and status not verified). Managed service-side OTel span emission was not verified (`docs.cloud.google.com` blocked automated reads). | (b) | Official Go client `pubsub/v1.42.0` (2024-08-19, opt-in, marked experimental) and Java client `v1.133.0` (2024-10-01; its default not verified). Off by default in Go. | [`pubsub.go`](https://github.com/googleapis/google-cloud-go/blob/main/pubsub/pubsub.go), [`trace.go`](https://github.com/googleapis/google-cloud-go/blob/main/pubsub/trace.go), [Go Pub/Sub `CHANGES.md`](https://github.com/googleapis/google-cloud-go/blob/main/pubsub/CHANGES.md), [Java Pub/Sub `CHANGELOG.md`](https://github.com/googleapis/java-pubsub/blob/main/CHANGELOG.md) | One reader, source read |
| Azure Service Bus | AMQP `ApplicationProperties`: legacy/default `Diagnostic-Id`, plus W3C `traceparent` and `tracestate` when `ActivitySource` support is enabled (`TryExtractTraceContext` prefers `traceparent`/`tracestate` then falls back to `Diagnostic-Id`). | Official `.NET` SDK (`Azure.Messaging.ServiceBus`) emits default `DiagnosticListener` tracing (Application Insights) and opt-in experimental OpenTelemetry `ActivitySource` spans (`Azure.Experimental.EnableActivitySource`). Managed service-side OTel span emission was not found on the pages read. | (b) + (f) | `DiagnosticListener` tracing in `7.0.0-preview.3` (2020-06-08); experimental OTel `ActivitySource` support existed by `7.13.0` (2023-03-08, which adds a tag to it; its first release not verified) and OTel semconv `1.23.0` in `7.17.0` (2023-11-14). Unlike most Azure client libraries released in or after November 2023 (OTel on by default), messaging OTel stays experimental and opt-in. | [Azure Core `Diagnostics.md`](https://github.com/Azure/azure-sdk-for-net/blob/main/sdk/core/Azure.Core/samples/Diagnostics.md), [`MessagingClientDiagnostics.cs`](https://github.com/Azure/azure-sdk-for-net/blob/main/sdk/core/Azure.Core/src/Shared/MessagingClientDiagnostics.cs), [Service Bus `CHANGELOG.md`](https://github.com/Azure/azure-sdk-for-net/blob/main/sdk/servicebus/Azure.Messaging.ServiceBus/CHANGELOG.md), [Azure Core `CHANGELOG.md`](https://github.com/Azure/azure-sdk-for-net/blob/main/sdk/core/Azure.Core/CHANGELOG.md) | Second reader, source read |
| Redis Streams | Flat stream entry field-value pairs (`XADD` / `XREAD` / `XREADGROUP`, with no separate header section). | No Redis server span emission was found (code search of `redis/redis`, `0` matches). Official `redis.io` OTel observability docs cover metrics only (`redis-py`, `go-redis`, `node-redis`). Official `redis/go-redis` `extra/redisotel` emits opt-in OTel `CLIENT` spans for commands and connection dials (`redis.dial`) with no stream-entry trace propagation found in `tracing.go` (`0` `traceparent` or propagation references); separate contrib (`opentelemetry-instrumentation-redis`) likewise traces commands without stream-entry propagation. | (b) + (e) | Official `redis/go-redis` `extra/redisotel` (opt-in command and dial spans only, no stream-entry propagation found; the release that introduced it and its date were not verified). Off by default. | [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/), [Redis client observability](https://redis.io/docs/latest/develop/clients/observability/), [`extra/redisotel/tracing.go`](https://github.com/redis/go-redis/blob/master/extra/redisotel/tracing.go), [OTel Python Redis README](https://github.com/open-telemetry/opentelemetry-python-contrib/blob/main/instrumentation/opentelemetry-instrumentation-redis/README.rst) | One reader, source read |
| BullMQ | Job options field `opts.telemetry.metadata` (serialized propagation metadata, with per-job `omitContext` and custom `metadata` overrides). | Official client emits `PRODUCER` (`add`, `addBulk`, `addFlow`), `CONSUMER` (`process`) and `INTERNAL` spans via core's `Telemetry` interface and official companion `bullmq-otel` (opt-in via `telemetry` option). BullMQ Pro (`QueuePro`, `WorkerPro`) uses the identical `telemetry: new BullMQOtel(...)` interface across Pro groups and batches. | (b) | Core `Telemetry` interface in `bullmq` `v5.22.0` (2024-10-31); official `bullmq-otel` `v1.0.0` (2024-11-01); BullMQ Pro telemetry guide updated 2024-12-10. Opt-in (off by default). | [BullMQ Traces](https://docs.bullmq.io/guide/telemetry/traces), [BullMQ Pro Telemetry](https://docs.bullmq.io/bullmq-pro/telemetry), [`telemetry.ts`](https://github.com/taskforcesh/bullmq/blob/master/src/interfaces/telemetry.ts), [BullMQ v5.22.0](https://github.com/taskforcesh/bullmq/releases/tag/v5.22.0), [`bullmq-otel` releases](https://github.com/taskforcesh/bullmq-otel/releases) | One reader, source read |
| Celery | Celery Message Protocol v2 `headers` dictionary (alongside workflow IDs `root_id` and `parent_id`; `correlation_id` travels in the message properties). | Separate contrib `opentelemetry-instrumentation-celery` hooks `before_task_publish` (`PRODUCER`, injects into `headers`) and `task_prerun` (`CONSUMER`, child by default, opt-in `use_span_links=True`). No span emission was found in Celery core (code search, `0` `opentelemetry`/`traceparent` matches). | (a) + (e) | No official OTel span emission found in Celery core; Message Protocol v2 headers carry user/contrib context. | [Celery Message Protocol](https://github.com/celery/celery/blob/main/docs/internals/protocol.rst), [OTel Celery instrumentation](https://github.com/open-telemetry/opentelemetry-python-contrib/blob/main/instrumentation/opentelemetry-instrumentation-celery/src/opentelemetry/instrumentation/celery/__init__.py) | One reader, source read |
| Sidekiq | Redis JSON job hash, written by client middleware before enqueue and read by server middleware around execution. | Separate contrib `opentelemetry-instrumentation-sidekiq` injects/extracts context in the job hash through the configured OpenTelemetry propagator (W3C only if so configured) (`PRODUCER`/`CONSUMER`, configurable `:link`, `:child` or `:none`). No span emission was found in Sidekiq core (code search, `0` matches; Sidekiq 5+ ships no middleware by default). Sidekiq Pro and Enterprise ship StatsD/DogStatsD runtime and historical metrics only; no built-in distributed tracing was found. | (a) + (e) | No official distributed tracing found in Sidekiq OSS, Pro or Enterprise on the pages and changelogs read. | [Sidekiq Middleware](https://github.com/sidekiq/sidekiq/wiki/middleware), [Sidekiq Pro Metrics](https://github.com/sidekiq/sidekiq/wiki/Pro-Metrics), [Sidekiq Pro Changes](https://github.com/sidekiq/sidekiq/blob/main/Pro-Changes.md), [Sidekiq Enterprise Changes](https://github.com/sidekiq/sidekiq/blob/main/Ent-Changes.md), [OTel Sidekiq client middleware](https://github.com/open-telemetry/opentelemetry-ruby-contrib/blob/main/instrumentation/sidekiq/lib/opentelemetry/instrumentation/sidekiq/middlewares/client/tracer_middleware.rb), [OTel Sidekiq server middleware](https://github.com/open-telemetry/opentelemetry-ruby-contrib/blob/main/instrumentation/sidekiq/lib/opentelemetry/instrumentation/sidekiq/middlewares/server/tracer_middleware.rb) | Second reader, source read |
| Temporal | Temporal `Header` payloads across Client, Workflow, Activity and Child Workflow boundaries under default key `_tracer-data` (Go SDK; Nexus header placement not verified) (W3C Trace Context and W3C Baggage; docs warn against secrets/PII in baggage because headers persist in Event History). | Both Temporal Server (opt-in `otel` YAML stanza exporting OTLP/gRPC via `opentelemetry-go`, off by default) and the official Go SDK (opt-in OTel tracing interceptors and a pre-release replay-safe OTel v2 plugin; other SDKs not verified) emit OTel spans. The Go SDK also ships opt-in Datadog and OpenTracing interceptors. | (b) + (d) + (f) | Official Go SDK `contrib/opentelemetry` in `v1.12.0` (2021-12-08, opt-in); Temporal Server OTel tracing in `v1.18.0` (2022-09-19; commit 2022-06-22, off by default). | [Temporal Server tracing](https://github.com/temporalio/temporal/blob/main/docs/development/tracing.md), [Temporal Server v1.18.0](https://github.com/temporalio/temporal/releases/tag/v1.18.0), [Context Propagation](https://docs.temporal.io/encyclopedia/context-propagation), [Go SDK Observability](https://docs.temporal.io/develop/go/platform/observability), [Go SDK OpenTelemetry v2](https://docs.temporal.io/develop/go/integrations/opentelemetry-v2), [`tracing_interceptor.go`](https://github.com/temporalio/sdk-go/blob/master/contrib/opentelemetry/tracing_interceptor.go), [Go SDK v1.12.0](https://github.com/temporalio/sdk-go/releases/tag/v1.12.0) | One reader, source read |
| River | `JobRow.Metadata` JSON (`[]byte`); `otelriver` injects W3C `traceparent`/`tracestate` keys on insert and extracts them on work to attach a span link (never parent, citing async delays). | River's Metrics page states, in its TypeScript section, that "River core has no OpenTelemetry dependency". Official Go companion plugin `riverqueue/rivercontrib/otelriver` (opt-in) emits `river.insert_many` and `river.work` (`CONSUMER`) OTel spans; non-Go SDKs rely on user middleware/plugins. River Pro uses the same `otelriver` plugin (with Pro batch error handling); no separate River Pro tracing system was found on the Pro changelog read. | (b) | Official `rivercontrib/otelriver` `v0.1.0` (2025-03-16, opt-in spans); Pro batch error handling `v0.8.0` (2026-05-15); opt-in `EnableTracePropagation` span-linking `v0.11.0` (2026-07-02, defaults to `false`). | [River OpenTelemetry](https://riverqueue.com/docs/open-telemetry), [River Metrics](https://riverqueue.com/docs/metrics), [River Pro Changelog](https://riverqueue.com/docs/pro/changelog), [`otelriver/middleware.go`](https://github.com/riverqueue/rivercontrib/blob/master/otelriver/middleware.go), [`rivercontrib` `CHANGELOG.md`](https://github.com/riverqueue/rivercontrib/blob/master/CHANGELOG.md) | Second reader, source read |
| Oban | `Oban.Job.meta` JSONB map (`field :meta, :map, default: %{}`). | Oban core (`oban-bg/oban`) emits Erlang `:telemetry` lifecycle events (`Oban.Telemetry`, for metrics, logging and error reporting) rather than distributed trace spans; Oban Pro builds worker hooks, workflows, batches, chains and chunks on the same foundation with no built-in distributed trace spans found. Separate contrib `opentelemetry_oban` wraps `insert` (`:producer`, injects into `meta`) and handles `:telemetry` job events (`:consumer`, `:child` / `:link` / `:none`). | (a) + (e) | `Oban.Telemetry` events since `v0.4.0` (release date not verified on the pages cited); no official distributed trace span emission found in Oban OSS or Oban Pro on the pages read. | [`Oban.Telemetry`](https://hexdocs.pm/oban/Oban.Telemetry.html), [`oban/job.ex`](https://github.com/oban-bg/oban/blob/main/lib/oban/job.ex), [Oban Pro features](https://oban.pro/pro), [Oban Pro overview](https://oban.pro/docs/pro/overview.html), [`opentelemetry_oban` README](https://github.com/open-telemetry/opentelemetry-erlang-contrib/blob/main/instrumentation/opentelemetry_oban/README.md), [`opentelemetry_oban/job_handler.ex`](https://github.com/open-telemetry/opentelemetry-erlang-contrib/blob/main/instrumentation/opentelemetry_oban/lib/opentelemetry_oban/job_handler.ex) | Second reader, source read |

### Is OpenTelemetry first-class across queues and brokers?

Across the confirmed cohort of **15** split queue and broker rows (denominator = 15;
categories are non-exclusive except `(a)`, which is mutually exclusive with `(b)`, `(c)`,
`(d)` and `(f)`), the snapshot **observed on 2026-12-11** is:

| Category | Count (out of 15) | Systems |
| --- | --- | --- |
| **(a)** Carrier only (no official span emission of any kind) | 4 / 15 | Apache Kafka, Celery, Sidekiq, Oban |
| **(b)** Official client OTel spans or OTel API, opt-in | 8 / 15 *(6 / 15 with messaging context propagation shown in the sources read; NATS .NET not verified)* | RabbitMQ (AMQP 0-9-1), NATS JetStream, Google Cloud Pub/Sub, Azure Service Bus, Redis Streams *(command and dial spans only in `go-redis/extra/redisotel`; no stream-entry trace propagation found)*, BullMQ, Temporal, River |
| **(c)** Official client OTel spans or OTel API, on by default | 0 / 15 | None found in the clients read |
| **(d)** Broker or server itself emits OTel spans or uses OTel API | 1 / 15 found *(2 unresolved)* | Temporal (opt-in `otel` YAML stanza, off by default). Unresolved: Google Cloud Pub/Sub's managed service (`not verified`) and Azure Service Bus's managed service (`not found` on the pages read). Not found on the other twelve rows |
| **(e)** Separate contrib or community OTel integration | 9 / 15 *(1 unknown)* | Apache Kafka, RabbitMQ (AMQP 0-9-1), NATS JetStream, AWS SQS, AWS SNS, Redis Streams, Celery, Sidekiq, Oban; RabbitMQ (AMQP 1.0) `(e)` is `not verified` |
| **(f)** Native or vendor tracing that is not OpenTelemetry | 7 / 15 | RabbitMQ (AMQP 0-9-1), RabbitMQ (AMQP 1.0), NATS JetStream, AWS SQS, AWS SNS, Azure Service Bus, Temporal |

Three findings bear directly on this queue:

- **Default-on OpenTelemetry client tracing was not found, and broker-emitted
  OpenTelemetry spans are rare (observed on 2026-12-11).** None of the 15 rows was found
  to enable OpenTelemetry client spans by default in the clients read (`0 / 15`), and
  Temporal (`1 / 15`, off by default) is the only server found emitting OpenTelemetry
  spans itself (AWS SNS Active Tracing and NATS JetStream `ADR-41` emit non-OTel
  vendor or native traces, both opt-in; managed Google Cloud Pub/Sub service-side tracing
  is `not verified`, and managed Azure Service Bus service-side tracing was not found).
  Even Azure's `.NET` SDK, whose client libraries released in or after November 2023
  mostly enable OpenTelemetry by default, kept `Azure.Messaging.ServiceBus` opt-in and
  experimental.
- **Official opt-in OpenTelemetry client integrations and pluggable telemetry hooks were
  added across 2021–2026 in the systems read.** Dated primary changelogs and release notes
  show these official opt-in additions: Temporal `sdk-go` `v1.12.0` (2021-12-08) and
  Server `v1.18.0` (2022-09-19); `Azure.Messaging.ServiceBus` `7.17.0` (2023-11-14, OTel
  semantic-convention names; its experimental `ActivitySource` predates `7.13.0`,
  2023-03-08); Google Cloud Pub/Sub Go `v1.42.0` (2024-08-19, opt-in) and Java `v1.133.0`
  (2024-10-01, tracing added; default not verified); BullMQ `v5.22.0` (`Telemetry`
  interface, 2024-10-31) with official `bullmq-otel` `v1.0.0` (2024-11-01) (the BullMQ Pro
  telemetry guide was last updated 2024-12-10; when Pro support arrived was not verified);
  `rabbitmq-dotnet-client` `v7.0.0` (2024-11-06); `rivercontrib/otelriver` `v0.1.0`
  (2025-03-16) and opt-in span-linking propagation `v0.11.0` (2026-07-02); and `nats.net`
  `v3.0.0` (`NATS.Client.OpenTelemetry`, 2026-07-10). Over the same period AWS added W3C
  trace ID support (2023-10-25) and an OTLP endpoint (2024-11-21) to X-Ray, then posted an
  end-of-support notice on 2025-11-26 (X-Ray SDKs and Daemon support ends 2027-02-25) and
  a support timeline with maintenance mode from 2026-02-25, recommending migration to
  OpenTelemetry. This dated evidence shows those named additions and one vendor's SDK
  transition; it does not establish a rate of growth or a cohort-wide retirement of vendor
  tracing (AWS SNS still documents native X-Ray active tracing).
- **Every surveyed system with official or contrib end-to-end propagation carries context
  in a slot kept apart from the application's body or arguments:** protocol headers or
  properties (Kafka, RabbitMQ, NATS, Celery), per-message attributes (SQS, SNS, Google
  Pub/Sub, Azure Service Bus), a named field of the job record beside its arguments
  (Sidekiq's job hash, River `Metadata`, Oban `meta`, BullMQ `opts.telemetry.metadata`)
  or Temporal's `Header`. Redis Streams is the exception: an entry is flat field-value
  pairs with no header section, and no official entry propagation was found. A per-item
  carrier does not by itself give each item its own origin: the OpenTelemetry AWS SDK
  instrumentation writes a per-entry `AWSTraceHeader` on SQS `SendMessageBatch` only when
  X-Ray propagation is enabled. For the paid editions checked
  (BullMQ Pro, River Pro, Oban Pro, Sidekiq Pro and Enterprise), no separate proprietary
  tracing backend beyond their open-source carrier and hook or plugin model was found on
  the pages read.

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
  qualifications above and stay one reader. In the 2026-12-09 pocket-reference reading,
  all five object-store rows are one reader (with source reads on MinIO and SeaweedFS). In
  the 2026-12-11 distributed-tracing reading, two independent reviewers re-read all cited
  sources across the six standards and fifteen queues and brokers: nine rows
  (`W3C Trace Context`, `OpenTelemetry messaging semantic conventions`,
  `CloudEvents distributed-tracing extension`, `RabbitMQ (AMQP 0-9-1)`,
  `RabbitMQ (AMQP 1.0)`, `Azure Service Bus`, `Sidekiq`, `River` and `Oban`) held with no
  finding against them and carry the second-reader grade (keeping source read on the six
  system rows among them), while the remaining twelve rows (three standards and nine queues
  and brokers, seven of which were revised with round-2 qualifications and one left with an
  open point) stay one reader (five with source reads).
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
- **Nothing from another system was installed or run.** Behaviour of another system under
  load, at a failure or at the edge of a documented limit is as its documentation or source
  states it, on 2026-11-12 for the main survey, on 2026-12-05 for the rank-width section,
  on 2026-12-09 for the pocket-reference section (SeaweedFS's `weed/command/s3.go` on
  2026-12-10), and on 2026-12-11 for the distributed-tracing section, where only this
  repository's own `pachinko` service (on 2026-12-09 for key edge cases and on 2026-12-11
  for HTTP header handling) and its Python double (on 2026-12-10) were run.
- **Unverified points in the rank-width reading (2026-12-05).** Whether Cassandra reserves
  any sentinel values inside its signed 64-bit write timestamp was not verified on the CQL
  page read. Kafka's KIP-280 wiki page was not fetched directly (only a mailing-list thread
  was reached), so KIP-280 is not cited as a shipped broker feature. Whether MongoDB's own
  server currently enforces a 2038 cap on `$clusterTime` was not verified from primary
  documentation because the Jira and community links returned by search redirected to the
  community landing page; the 2038 top-bit consequence above rests on the verified BSON
  Timestamp layout (`uint64` with 32-bit epoch seconds in the high bits) and arithmetic.
- **Unverified points in the pocket-reference reading (2026-12-09).** On the MinIO
  documentation and source files read, an explicit prose statement about `ListObjectsV2`
  visibility immediately after a `PUT` (beyond write-quorum acknowledgement in erasure
  coding) and any maximum `/` directory depth narrower than the 1,024-byte (or 4,096-byte
  extended) key limit and 255-byte segment limit were not found. On the SeaweedFS wiki
  pages read, an explicit prose statement on `ListObjectsV2` visibility immediately after
  `PutObject` across multi-filer deployments was not found (single-filer `CreateEntry`
  writes synchronously to `FilerStore`), and the `Amazon-S3-API` wiki table disagrees with
  current source in two places whose runtime behaviour was not tested: it states "Allows
  more than `/` as a delimiter: No" where `s3api_object_handlers_list.go` handles non-`/`
  delimiters, and "Same path for both a file and a folder: No" where `putToFiler`
  (`MarkPrefixObject`) and `Filer.ensureParentDirectoryEntry` allow ordinary keys and
  longer keys beneath them to coexist. Garage's source host
  (`git.deuxfleurs.fr`) answered the executor's fetch on 2026-12-09 with an anti-bot
  proof-of-work challenge, so the source was not read; from `garagehq.deuxfleurs.fr`
  documentation and its Admin API v2 OpenAPI specification alone, Garage's exact S3
  bucket-name character rules, S3 `DeleteBucket` on a non-empty bucket, S3 writes to a
  missing bucket, whether `/` in an S3 key is encoded on the wire, whether an empty S3
  object key is rejected, character restrictions beyond LMDB's 479-byte S3 object-key
  limit, how a multi-segment key is stored internally, exact object-key length bounds under
  `db_engine = "sqlite"` or `"fjall"`,
  `ListObjectsV2` ordering, page size and `delimiter` / `continuation-token` behaviour, and
  whether `consistency_mode = "consistent"`'s read-after-write quorum guarantee extends to
  `ListObjectsV2` right after `PutObject` were not verified.
- **Unverified points in the distributed-tracing reading (2026-12-11).** `docs.cloud.google.com`
  blocked automated browse requests on 2026-12-11, so managed Google Cloud Pub/Sub
  service-side OpenTelemetry span emission was not verified (all Pub/Sub client facts come
  directly from `googleapis/google-cloud-go` and `googleapis/java-pubsub`). Dedicated
  separate OpenTelemetry contrib instrumentation `(e)` for RabbitMQ's AMQP 1.0 clients was
  not found in `open-telemetry/opentelemetry-java-instrumentation` and stays not verified.
  Explicit documentation of per-record header retention during Apache Kafka log compaction
  was not found on the message-format page read, and managed Azure Service Bus service-side
  OpenTelemetry span emission was not found on the Azure SDK pages read. For Sidekiq Pro
  and Enterprise, River Pro and Oban Pro, no separate proprietary distributed tracing system
  was found on the official pages and changelogs read. Absence statements in the
  distributed-tracing rows (no broker, server or core span emission, no paid-edition
  tracing) rest on the pages read and on code searches of the named repositories on
  2026-12-11; they mean not found, not absent. The required and recommended OpenTelemetry
  messaging attributes were not recorded. NATS `.NET` context propagation, the Google
  Pub/Sub Java client's carrier and default, Temporal's non-Go SDKs, the first AMQP 1.0
  Java client release with observation, the release that added Kafka record headers, what
  `apache/kafka` uses `io.opentelemetry.proto` for, the first `go-redis` release with
  `extra/redisotel` tracing, and the dates of `nats-server` `v2.14.0` and `Oban.Telemetry`
  `v0.4.0` were not verified.

## Related pages

- [Specifications](../../docs/explanation/specifications.md)
- [Architecture](../../docs/explanation/architecture.md)
- [Terminology](../../docs/project/terminology.md)
- [Decision 0019](../../docs/decisions/0019-service-runtime-tokio-and-http.md), which closed
  question 8, one of the nine questions no longer in the module
- [Decision 0020](../../docs/decisions/0020-held-set-until-lease-ends.md), why a record stays
  held until its lease ends, the answer that closed questions 9 and 10
- [Decision 0023](../../docs/decisions/0023-pocket-order.md), why the queue has one pocket order
  carried on active pockets (`Pocket.position`)
- [Decision 0025](../../docs/decisions/0025-caller-contract.md), the caller contract for lease
  identifiers, publish answers and named refusals
- [Decision 0027](../../docs/decisions/0027-no-joining.md), dropping joining and fixing the single
  and batch publish routes
- [`pachinko.allium`](../../docs/specs/pachinko.allium), the root module
- [HTTP API](../../docs/reference/http-api.md), the wire shape that carries `rank` as a JSON number
  and keys in the `PUT` path or `POST /records` body
- [Testing](../../docs/reference/testing.md), the scenario catalog including S020's key round-trip
