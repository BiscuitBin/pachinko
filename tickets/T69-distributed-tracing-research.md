---
id: T69
title: "Research distributed tracing through pachinko, prototype trace propagation in a spike, and put the options to the maintainer"
status: todo
depends_on: []
parallel_with: []
branch: ticket/t69-distributed-tracing-research
estimated_size: L
---

# T69: Research distributed tracing through pachinko, prototype trace propagation in a spike, and put the options to the maintainer

## Context

`pachinko` is an in-memory queue of pockets served over HTTP/1.1 with JSON bodies
(`docs/specs/pachinko.allium`, `docs/reference/http-api.md`). Publishers write keyed,
ranked records with opaque byte payloads into pockets; consumers lease one pocket at a
time, pull bounded batches of its oldest queued records, and ack, nack, renew or release
under the lease. Today nothing carries distributed trace context across the queue from a
publishing service to a consuming service, and the service emits only formatted log lines
to standard error.

### The maintainer's request (2026-12-10)

On 2026-12-10 the maintainer requested this work:

> A research ticket plus a spike on how distributed traces travel from a publishing
> service, through pachinko, to a consuming service. It answers:
>
> 1. Best practice: W3C Trace Context (`traceparent`/`tracestate`) and Baggage; the W3C
>    trace-context protocol drafts for AMQP and MQTT; the OpenTelemetry messaging semantic
>    conventions (span kinds, the create/publish/receive/process/settle operations, and
>    when to use parent versus links); CloudEvents' distributed-tracing extension.
> 2. What other task queues and brokers do: at least Kafka, RabbitMQ/AMQP 0-9-1 and 1.0,
>    NATS JetStream, AWS SQS/SNS (message attributes and `AWSTraceHeader`), Google
>    Pub/Sub, Azure Service Bus, Redis Streams/BullMQ, Celery, Sidekiq, Temporal, and the
>    Postgres-backed queues River and Oban. For each: where the context travels, whether
>    the broker or its official client creates spans, and whether OpenTelemetry is
>    first-class (built in) or an add-on. Primary sources only.
> 3. Is OpenTelemetry first-class? How common it is for a queue or broker to treat OTel
>    spans as a built-in feature, and the trend.
> 4. Supersede and redelivery: when a newer version supersedes, or a nack or lapse
>    redelivers, should the consumer's span be a child of the publish span, linked to it,
>    or both? Which publish context wins on supersede?
> 5. Batch publish and pull: how one span covers many producer contexts, using links, per
>    the messaging conventions.
> 6. Service-side spans: should pachinko itself emit spans for publish, pull, ack and
>    lapse, with messaging attributes? How would that sit behind an effect trait in
>    libpachinko (invariant 2; a new kind of effect needs a decision record first)?
> 7. Wire format: W3C headers on the HTTP request, a context field stored with the pocket
>    and returned on pull, or both; size limits; validating a caller-supplied
>    `traceparent` (untrusted input); sampling.

This ticket is research plus a throwaway spike. On the ticket branch
`ticket/t69-distributed-tracing-research` it rules nothing and changes no behaviour, no
specification, no crate code, no Quint model, no Python double, no `Cargo.toml` and no
`Cargo.lock`. It confirms scope and the attachment point with the maintainer, reads
primary sources, records what they say in `docs/explanation/prior-art.md`, writes the
options and design trade-offs (with a clearly labelled executor recommendation) in a new
handbook page `docs/explanation/distributed-tracing.md`, proves the mechanics in a
throwaway prototype on a separate spike branch `spike/t69-trace-propagation` (pushed and
never merged), puts the options and spike evidence to the maintainer for a ruling, and
records the ruling in the hand-back. It writes decision `0033` only if the ruling asks for
a decision record now, and drafts follow-up tickets (`T70`, `T71`) only if the maintainer
asks for them.

Nothing in this ticket re-opens a settled ruling or exclusion. Where an option meets an
existing invariant, decision record or exclusion, the page and the hand-back state the
tension explicitly and put it to the maintainer as a question.

### What exists today

Re-read each item at step 2; these were verified on `origin/quint-spec` at `6778e9b`. They
are cited by item, not by line.

- **`tracing` is already a dependency, for formatted log lines only, with no
  OpenTelemetry.** The workspace `Cargo.toml` (`[workspace.dependencies]`) and
  `crates/pachinko/Cargo.toml` depend on `tracing` (`0.1.44`, `default-features = false`,
  `features = ["std"]`) and `tracing-subscriber` (`0.3.23`, `default-features = false`,
  `features = ["fmt", "std"]`). Their decision-0007 note in root `Cargo.toml` states that
  they write the service's log lines to standard error, `fmt` only, with no
  `#[instrument]` attribute macro. `crates/pachinko/src/serve.rs` installs
  `tracing_subscriber::fmt().with_writer(io::stderr).with_max_level(config.log_level())`
  from `--log-level` alone (reading no `RUST_LOG`). The service emits `tracing` log events
  only: per-request `debug` in `log_request` (`crates/pachinko/src/http.rs`; the default
  `info` level writes no per-request line), non-empty tick `info` and dropped-pull `debug`
  in `crates/pachinko/src/actor.rs`, unmapped-refusal `error` in
  `crates/pachinko/src/http.rs`, and shutdown `info` / `warn` in
  `crates/pachinko/src/serve.rs`. It creates no `tracing::span!` anywhere and reads no
  tracing headers. `crates/libpachinko/Cargo.toml` has no `tracing` dependency (its only
  normal dependency is `thiserror`). No OpenTelemetry crate is a dependency anywhere
  (`Cargo.toml`, `Cargo.lock`, `crates/*/Cargo.toml`, `fuzz/`, `loadgen/`). No file under
  `docs/`, `crates/`, `docs/specs/`, `double/` or `quint/` names `traceparent`,
  `tracestate` or OpenTelemetry.
- **Records and pockets carry no headers or metadata; payloads are opaque; unknown JSON
  fields are refused.**
  - In `docs/specs/pachinko.allium`, `entity Pocket` holds `key`, `status`, `position`
    (when `queued | leased`) and `consecutive_expiries`. `entity Record` holds `pocket`,
    `key`, `rank`, `payload`, `position`, `status`, and when `held`: `held_rank`,
    `held_payload`, `mark`, `nacked_at` and `deferred_position`. `entity SupersededRecord`
    holds `pocket`, `key`, `rank`, `payload`, `reason`, `shed_at` and `expires_at`.
    `entity DeadLetter` holds `pocket`, `key`, `rank`, `payload`, `nacked_by`,
    `nacked_at` and `expires_at`. None carries headers, attributes or metadata.
  - The module's Vocabulary defines `Payload` as "the opaque bytes a record carries;
    pachinko never reads them", `Record` as "the one slot a record key has in a pocket,
    carrying the latest rank and payload. Never message.", `Publisher` as "Never
    producer.", `Consumer` as "Never holder, subscriber or worker.", and `Dead letter`
    (`docs/project/terminology.md`) as "Never poison message."
  - In `crates/libpachinko/src/`, `Publication` (`queue/types.rs`), `HeldRecord` and
    `MarkedRecord` (`ids.rs`), and `RecordView` (`records.rs`) carry only key, rank,
    payload (and mark / position where applicable).
  - On HTTP (`docs/reference/http-api.md`), single publish is
    `PUT /pockets/{pocket_key}/records/{record_key}` (`PublishBody { rank, payload }`),
    batch publish is `POST /records` (`BatchBody { records: Vec<BatchRow> }` where
    `BatchRow` carries `pocket_key`, `record_key`, `rank`, `payload`, answering
    `200 {"outcomes": [...]}` including per-row `"equal_rank"`), pull is
    `POST /consumers/{consumer_id}/pull` (`PullBody { limit }`, returning a batch of
    records from one pocket or `{"outcome": "no_pocket"}`), lease read is
    `GET /consumers/{consumer_id}/lease` (returning the active lease and its held records
    with `mark`, or `204`), and lease actions are `POST /leases/{lease_id}/ack` and
    `/nack` (`SettleBody { consumer_id, record_key }`) and `/renew` and `/release`
    (`LeaseBody { consumer_id }`).
  - Since `tickets/T54-reject-unknown-fields.md` (`status: done`), all six JSON request
    structs (`PublishBody` and `PullBody` in `crates/pachinko/src/http.rs`, `BatchBody`
    and `BatchRow` in `crates/pachinko/src/http/batch.rs`, and `SettleBody` and
    `LeaseBody` in `crates/pachinko/src/http/leases.rs`) carry
    `#[serde(deny_unknown_fields)]`. Every JSON request body refuses any field its route
    does not read with `400 bad_request` (naming the unknown field, and on `POST /records`
    with its 0-based `records[n]` path), applying nothing. That bears directly on Option A
    (callers cannot pass ad-hoc top-level JSON fields alongside `rank` and `payload`; they
    must embed trace context inside the opaque base64 `payload` bytes) and Option B (an
    opaque metadata map requires an explicit schema addition).
  - Request-shape limits (`crates/pachinko/src/config.rs`, `docs/reference/http-api.md`,
    `docs/explanation/security-model.md`): `--max-body-bytes` (16 MiB), `--max-batch-rows`
    (1,000), `--max-payload-bytes` (1 MiB) and `--request-timeout-ms` (30,000 ms). No
    route reads any HTTP header beyond `Content-Length` (and axum/hyper framing).
- **Mapping questions 4 and 5 onto `docs/specs/pachinko.allium` (and why the attachment
  point is open).** The module declares three surfaces — `Publishing`, `Consuming` and
  `Timekeeping` — and these named rules govern the lifecycle of a version:
  - *Rules that create or replace a version (`Publish`):*
    - `PublishIntoNewPocket`: creates a new `Pocket` and its first `Record` (one version).
    - `PublishNewKey`: creates a new `Record` in an existing `Pocket` and emits
      `PocketTouched`.
    - `Supersede`: replaces `record.rank` and `record.payload` in place when
      `rank > record.rank` and either `record.status = queued` or
      `record.status = held and record.deferred_position != null`; immediately sheds the
      losing unheld (queued or deferred) version as a `SupersededRecord`
      (`reason: superseded`) and emits `PocketTouched`.
    - `DeferBehindHeldVersion`: when `rank > record.rank` and `record.status = held` with
      `deferred_position = null`, keeps the held version intact (`held_rank`,
      `held_payload`) and writes the newer version to `record.rank` and `record.payload`
      with a `deferred_position`; emits `PocketTouched`. While deferred, **two distinct
      versions coexist on the same `Record` slot**.
    - `DropStalePublish`: when `rank < record.rank`, leaves the stored record untouched
      and drops the incoming version straight into `SupersededRecord` (`reason: stale`);
      does not emit `PocketTouched`.
    - Equal rank (`rank = record.rank`): covered by no rule; rejected and changes nothing.
    - `ReviveIdlePocket` and `ReviveParkedPocket`: answer `PocketTouched` to re-queue an
      `idle` or `parked` pocket; neither creates a version of its own.
  - *Rules that hand out records (`Pull`):*
    - `PullClaimsFrontPocket` and `PullWithinLease`: return a `Batch` of zero or more
      queued records from one `Pocket` (bounded by `min(limit, config.max_pull_batch)`)
      and emit `Handed` per record; `HoldRecord` moves each to `held` (copying `rank` and
      `payload` to `held_rank` and `held_payload`). One pull batch spans many records that
      may come from different publishers and traces. Likewise, HTTP `POST /records` runs
      `Publish` once per row, so one HTTP publish request may create or supersede versions
      across many keys and pockets.
  - *Rules that mark records (`Ack` and `Nack`):*
    - `AckMarksRecord` (and `AckRepeats`) and `NackMarksRecord` (and `NackRepeats`): mark
      the held version (`acked` or `nacked`) and extend `lease.expires_at`; nothing is
      removed or requeued until the lease ends.
  - *Rules that end a lease, redeliver or shed (`Release`, `Tick`, `LeaseLapses`, `Freed`,
    and decay):*
    - A lease ends via `ReleaseRequeuesPocket` / `ReleaseIdlesEmptyPocket`, or in a `Tick`
      via `LeaseLapses` -> `LeaseExpiryKeepsPocketAtFront` / `LeaseExpiryIdlesEmptyPocket`
      / `LeaseExpiryParksPocket`, each emitting `Freed` per held record.
    - **Redelivery of the same version** happens only in `RequeueUnsettledRecord`
      (`mark = unsettled`, `deferred_position = null`), triggered by either a release or a
      lapse (after `LeaseExpiryParksPocket`, the unsettled record is requeued inside the
      parked pocket and waits for a publish to trigger `ReviveParkedPocket`).
    - **Nack does not redeliver the nacked version.** `DeadLetterNackedRecord` removes the
      record and creates a `DeadLetter`; `DeadLetterNackedVersionQueueDeferred` creates a
      `DeadLetter` for the nacked held version and queues the *deferred newer version* at
      its arrival position. Question 4's wording ("or a nack or lapse redelivers")
      therefore maps onto two distinct mechanisms in the specification: redelivery of an
      unsettled version on release or lapse (`RequeueUnsettledRecord`), and dead-lettering
      of a nacked version (`DeadLetterNacked*`) with optional queueing of a distinct
      deferred newer version (`DeadLetterNackedVersionQueueDeferred`).
    - **Supersede of an unsettled held version at lease end:**
      `SupersedeUnsettledHeldVersion` (`mark = unsettled`, `deferred_position != null`)
      sheds the held version as a `SupersededRecord` (`reason: superseded`) and queues the
      newer deferred version at the held version's position.
    - **Consumption of an acked version:** `ConsumeAckedRecord` removes the record;
      `ConsumeAckedVersionQueueDeferred` consumes the held version and queues the newer
      deferred version at its arrival position.
    - **Decay:** `SupersededRecordDecays` and `DeadLetterDecays` remove due shed entries
      in a `Tick` (after `TickMovesTimeOn` and due `LeaseLapses`).
  - *Why the attachment point is open:* The maintainer's request says "a context field
    stored with the pocket and returned on pull". In `docs/specs/pachinko.allium`, however,
    a pocket holds many records from potentially unrelated publishing requests, and a held
    record with a deferred version carries two versions simultaneously; supersede, defer,
    drop-stale, requeue and dead-letter act on records and on versions of a record, not on
    pockets. Whether context attaches to a **pocket**, a **record slot**, or **one version
    of a record** (and whether shed entries carry it) is therefore put to the maintainer
    at Stop 1 (step 3) and never settled in advance.
- **Effects boundary, runtime and dependency policy.**
  - `AGENTS.md` invariant 2, `docs/decisions/0003-effects-behind-traits.md` and
    `docs/decisions/0008-std-library.md`: `libpachinko` performs no effect itself. The six
    named effects are the clock, randomness, the filesystem, the network, the environment
    and threads; two effect traits exist (`Clock` in `crates/libpachinko/src/clock.rs` and
    `LeaseIds` in `crates/libpachinko/src/lease_ids.rs`), alongside the `PocketRecords`
    store seam (`crates/libpachinko/src/records.rs`). **A new kind of effect** — such as
    emitting tracing spans from inside `libpachinko` — **needs a decision record before
    any library code** (and, if a telemetry crate is banned in `libpachinko`, matching
    updates to `scripts/check-effects.sh` and its probe fixture). Spans emitted solely in
    `crates/pachinko` sit outside `libpachinko` and need no library effect trait, but see
    only service-boundary operations unless the library surfaces rule outcomes or hooks.
  - `docs/decisions/0019-service-runtime-tokio-and-http.md`: the service runs on tokio and
    axum with one owner task (`crates/pachinko/src/actor.rs`) reading commands from a
    bounded mpsc channel (`Command`) and ticks on a `biased;` lane, replying over oneshot.
    Spans that span handler -> mpsc -> owner task must cross that channel explicitly.
    Decision 0019's evidence also shows that a per-request `INFO` log line cost PR 39
    about one third of its single-record publish rate (99,161 vs 157,715 records/s).
  - `docs/decisions/0007-dependency-policy.md`: any new workspace dependency uses a full
    `x.y.z` caret range in `[workspace.dependencies]`, is pinned in `Cargo.lock` with
    `--locked` gates, passes offline `just deny`, and carries a decision-0007 note.
  - `docs/decisions/0025-caller-contract.md`: fixes what each action answers and names the
    refusals and their check order; any refusal for malformed or oversized trace context
    meets this contract.
- **Handbook, outward links and exclusions.**
  - `docs/explanation/prior-art.md` (`canonical_for: [prior_art]`) records three dated
    readings: the main survey (2026-11-12), the width of a rank (2026-12-05), and how a
    pocket is referenced (2026-12-09, with one source read on 2026-12-10). It surveys no
    distributed tracing specification or broker tracing practice.
  - `docs/reference/documentation-contract.md` ("Links that leave the repository") allows
    only four pages to link outward (`https://`): decision 0005, `docs/reference/api.md`,
    `docs/how-to/deploy-to-github-pages.md`, and `docs/explanation/prior-art.md`, each
    link to a whole page and never to a heading. **Choice for this ticket:** the new
    recommendation page `docs/explanation/distributed-tracing.md` links **inward only**,
    citing every external standard and system through `docs/explanation/prior-art.md`.
    This keeps the four-page outward-link boundary intact and leaves
    `docs/reference/documentation-contract.md` untouched.
  - `docs/project/purpose-and-scope.md` explicitly keeps persistence, authentication and
    TLS out of scope ("No persistence, authentication or TLS").

**Not verified when this ticket was written:** what `axum` 0.8.9 / `hyper` 1.12.0 answers
to a request carrying an oversized or syntactically malformed custom HTTP header (such as
an oversized `traceparent` or `tracestate` header), and which exact OpenTelemetry Rust
crate versions build cleanly against `rustc 1.99.1`, `tracing 0.1.44` and `axum 0.8.9` for
the spike branch. Step 2 establishes the header behaviour from pinned source (and an
uncommitted scratch run if needed); Stop 3 confirms the spike crate set before any crates
are fetched on `spike/t69-trace-propagation`.

### Nothing here about another system or specification is evidence yet

Every specification, draft, standard, broker and task queue named in the maintainer's
request above is a **lead for step 4 to verify**, never an established fact. Nothing about
W3C Trace Context, W3C Baggage, the W3C AMQP/MQTT drafts, OpenTelemetry messaging semantic
conventions, CloudEvents, Kafka, RabbitMQ, NATS JetStream, AWS SQS/SNS, Google Pub/Sub,
Azure Service Bus, Redis Streams/BullMQ, Celery, Sidekiq, Temporal, River or Oban has been
checked in phase 1. The rules for step 4's research:

- **Every claim about another system or specification cites its primary source:** the
  standards body's specification or draft (W3C, OpenTelemetry, CloudEvents, OASIS), the
  product's official documentation, or its official source repository, recording the exact
  URL fetched, the date read, and a quoted sentence or table row. Blog posts, forum
  answers, third-party tutorials, secondary summaries and assistant recollection are not
  sources.
- **A claim that cannot be sourced is reported as unverified, never asserted.** Anything a
  source is silent on or that cannot be reached goes into the hand-back with what was
  tried and into `docs/explanation/prior-art.md` as "not found" (pages read are silent) or
  "not verified" (source unreachable or unanswered), in the page's existing sense.
- **This ticket gives no URLs.** The executor locates each authority's own page at step 4
  and records the exact URL fetched. A URL typed from memory is the same defect as a fact
  typed from memory.
- **One system's statement is that system's alone.** Whether queues agree is unknown until
  they are read; never assert "brokers do X" without naming each verified system behind
  the statement.
- **Fetching needs the network.** Step 4's reads (and step 7's breakage-reviewer re-reads)
  are authorised read-only steps that send nothing about this repository.

### The tickets a change would touch

If the maintainer rules for a change at Stop 4 (step 11), these tickets are re-read first.
None is edited by this ticket. Statuses below were read from `tickets/README.md` at
`6778e9b`:

- **T51 (`tickets/T51-answers.md`, `status: todo`):** lands what each action answers
  (`Published`, `Renewed`, `Marked`, `Released`, and batch `expires_at`) across every
  layer. Returning trace context on pull or the lease view, or pairing trace propagation
  with action answers, meets T51.
- **T52 (`tickets/T52-refusals.md`, `status: todo`):** lands decision 0025's named
  refusals and their check order. If invalid or oversized trace context or metadata is
  refused in the specification rather than strictly at the HTTP layer, it meets T52's
  refusal names and ordering.
- **T60 (`tickets/T60-record-names-and-put-route.md`, `status: todo`, holding decision
  `0030`):** lands slash-delimited record names, `InvalidRecordName`, the raw-path
  `PUT /records/{*name}` single-publish route, and `pocket_key` on `ack` / `nack`. Any
  header or JSON field added to publish, pull, lease view or settle meets T60's routes and
  payload shapes.
- **T54 (`tickets/T54-reject-unknown-fields.md`, `status: done`, merged):** landed
  `#[serde(deny_unknown_fields)]` on every JSON request body (`400 bad_request`). Any new
  JSON field in Options B, C or D must be declared explicitly, and Option A must travel
  inside the opaque `payload` bytes.
- **T48 (`tickets/T48-bound-rank-to-signed-64-bit.md`, `status: todo`):** bounds `rank` to
  signed 64-bit integers and introduces `RankOutOfRange` on `Publish`, establishing the
  pattern for specification-level input bounds that any trace-context or metadata bound
  would mirror.

### Risks (`CONVENTIONS.md` §13)

- **A claim from memory in a handbook page.** `docs/explanation/prior-art.md` is valuable
  only while every row traces to a primary source read on a stated day. Every row of the
  new section carries its whole-page URL and date read, or says "not verified".
- **A borrowed word.** OpenTelemetry's messaging semantic conventions and most brokers say
  "message", "producer" and "poison message", whereas `docs/specs/pachinko.allium` and
  `docs/project/terminology.md` fix `Record` ("Never message"), `Publisher` ("Never
  producer"), `Consumer` ("Never holder, subscriber or worker") and `Dead letter` ("Never
  poison message"). Both `docs/explanation/prior-art.md` and
  `docs/explanation/distributed-tracing.md` keep another system's or specification's words
  strictly for that system or specification, use pachinko's words for pachinko, and add no
  domain word.
- **An assumed attachment point.** The maintainer's request says "stored with the pocket",
  while `pachinko.allium`'s supersede, defer, drop-stale, requeue and dead-letter rules
  act on records and versions of a record. Assuming pocket-level, record-level or
  version-level attachment before Stop 1 is the defect step 3 prevents.
- **Treating nack as redelivery.** In `pachinko.allium`, a nacked version becomes a
  `DeadLetter` at lease end (`DeadLetterNacked*`) and is never redelivered; redelivery of
  an unsettled version happens on release or lapse (`RequeueUnsettledRecord`), while a
  newer version deferred behind a nacked or acked version is queued as a new version
  (`*VersionQueueDeferred`). Confusing the two would mis-specify span links and parents.
- **A recommendation that reads as a ruling.** `docs/explanation/distributed-tracing.md`
  names a recommended option, labelled explicitly as the executor's recommendation, and no
  text outside this ticket's post-ruling hand-back treats an option as adopted.
- **Statements the new section makes false in `docs/explanation/prior-art.md`.** The page's
  introduction dates its three earlier readings and its "What this page does not
  establish" lists their limits. Adding a fourth reading without reconciling those
  sentences leaves the page self-contradictory.
- **Outward links on a page not permitted to carry them.**
  `docs/reference/documentation-contract.md` restricts outward `https://` links to four
  named pages. `docs/explanation/distributed-tracing.md` links inward only and cites
  primary sources via `docs/explanation/prior-art.md`.
- **Spike leakage onto the ticket branch or outside the worktree.** Prototype code and
  OpenTelemetry crates stay strictly on `spike/t69-trace-propagation`, which is never
  merged into `ticket/t69-distributed-tracing-research` or `origin/quint-spec`. Installing
  or running a collector, Docker container or external tool requires explicit maintainer
  authorisation.
- **Untrusted caller input on an unauthenticated service.** Because the service has no
  authentication (`docs/project/purpose-and-scope.md`, `docs/explanation/security-model.md`),
  caller-supplied `traceparent`, `tracestate`, `baggage` or metadata are untrusted input
  that can cause unbounded memory growth (especially alongside `NeverRefusedForCapacity`),
  forced trace sampling / backend amplification, or malformed attribute injection.
- **Unmeasured throughput and memory cost.** Decision 0019 showed a per-request `INFO` log
  cost a third of publish throughput; a small throwaway spike proves trace shape and API
  ergonomics, not production throughput or RSS overhead, and the recommendation page says
  so honestly.
- **Adding a new effect kind to `libpachinko` without a decision record.** Under
  `AGENTS.md` invariant 2 and decisions `0003` and `0008`, emitting spans behind a
  `libpachinko` effect trait is a new kind of effect and needs a decision record first.
- **Tickets in flight.** `T48`, `T51`, `T52` and `T60` are `todo` on `origin/quint-spec`
  and may merge while this ticket runs; step 2 and step 13's closing merge reconcile any
  moved facts.
- **The network at authorised steps, none in `just check`.** Step 1 (`just initialize`),
  step 4 (primary-source reads), step 7 (breakage-reviewer URL re-reads), step 8
  (`just check-links-online`, if authorised), step 9/10 (`cargo` crate fetch on the spike
  branch, if authorised) and step 13 (`git fetch origin`) each use the network only where
  authorised; `just check` stays strictly offline.
- **lychee, markdownlint, shell-fences and typos over `tickets/`.** Ticket prose writes
  repository paths and URLs as code spans, never Markdown links; every shell fence obeys
  `scripts/shell_fences.py` (`shellcheck`).

## Goal

`docs/explanation/prior-art.md` holds a new primary-source section surveying distributed
tracing specifications and the confirmed queues and brokers (where context travels, who
creates spans, whether OpenTelemetry is first-class or an add-on, with whole-page URLs and
dates read or "not verified", plus reconciled introduction and limits). A new inward-only
handbook page `docs/explanation/distributed-tracing.md` is registered in
`docs/manifest.yml` and reachable from `docs/README.md`, sets out Options A to D (plus any
option found by research, labelled as found), names the executor's recommendation
(labelled as such, never as a ruling), and answers questions 4 to 7 mapped onto
`docs/specs/pachinko.allium`'s rules. A throwaway prototype on `spike/t69-trace-propagation`
(pushed, never merged) carries a `traceparent` through publish, pull and ack in the Rust
service and demonstrates the resulting trace — including a link on supersede or redelivery
— via an in-memory or stdout exporter, with its quoted output recorded in this ticket's
hand-back headed by the spike commit SHA. The maintainer has been given the research, the
recommendation page and the spike output, has ruled on the options, and the ruling is
quoted and dated in the hand-back (with conditional decision `0033` and follow-up tickets
`T70`/`T71` written only if explicitly requested). On the ticket branch, `docs/specs/`,
`crates/`, `quint/`, `double/`, `Cargo.toml` and `Cargo.lock` are byte-for-byte unchanged
against `origin/quint-spec`.

## Non-goals

- No change under `crates/`, `docs/specs/`, `quint/` or `double/` on the ticket branch.
- No change to `Cargo.toml` or `Cargo.lock` on the ticket branch, and no dependency added
  on the ticket branch (spike dependencies live solely on `spike/t69-trace-propagation`,
  which is never merged).
- No change to `docs/reference/http-api.md`, `docs/reference/testing.md`,
  `docs/project/terminology.md` or `docs/reference/documentation-contract.md`.
- No collector, Docker container or external tool installed or run without the
  maintainer's explicit authorisation.
- No ruling by this ticket, and no option or attachment point treated as chosen before the
  maintainer rules.
- No decision record `0033` unless the maintainer's Stop 4 ruling explicitly asks for a
  record now rather than in a follow-up.
- No follow-up ticket file (`T70`, `T71`) unless the maintainer explicitly asks for it at
  Stop 4 and approves it at Stop 5.
- No re-opening of persistence, authentication or TLS (`docs/project/purpose-and-scope.md`),
  one queue per deployment, decision `0023`, decision `0025`, decision `0026`, decision
  `0027` or `NeverRefusedForCapacity`.
- Nothing installed and nothing run from any queue or broker surveyed in step 4.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/explanation/prior-art.md` | shared, own lines | The new distributed-tracing survey section; reconciled introduction dates and methods, "How to read the evidence" and "What this page does not establish"; a line under "Related pages" linking `docs/explanation/distributed-tracing.md` and any newly cited handbook page |
| `docs/explanation/distributed-tracing.md` | new | Options A to D (plus any found option), the executor's recommendation (labelled as such), and the analysis of questions 4 to 7 mapped onto `pachinko.allium`; inward links only, citing primary sources through `docs/explanation/prior-art.md` |
| `docs/manifest.yml` | shared, own lines | Registration entry for `explanation/distributed-tracing.md` (`canonical_for: ["distributed_tracing"]`); conditional entry for `decisions/0033-<slug>.md` only if the Stop 4 ruling asks for decision `0033` now |
| `docs/README.md` | shared, own lines | Link to `explanation/distributed-tracing.md` under Understand |
| `tickets/README.md` | shared, own lines | T69's Index row and Status cell; conditional rows for `T70` and `T71` only if the maintainer asks for them at Stop 4 and approves them at Stop 5 |
| `tickets/T69-distributed-tracing-research.md` | ticket | `status:` and hand-back notes |
| `docs/decisions/0033-<slug>.md` | new, only if the ruling asks for it | Decision `0033` recording the Stop 4 ruling now rather than in a follow-up (slug chosen from the ruling) |
| `docs/decisions/README.md` | shared, own lines, only if the ruling asks for decision `0033` | Table row and numbering sentence for decision `0033` |
| `tickets/T70-<slug>.md` | new, only if asked at Stop 4 and approved at Stop 5 | First follow-up ticket drafted from the ruling (slug chosen from the ruling) |
| `tickets/T71-<slug>.md` | new, only if asked at Stop 4 and approved at Stop 5 | Second follow-up ticket drafted from the ruling, if the work splits into two (slug chosen from the ruling) |

The throwaway spike on `spike/t69-trace-propagation` is outside this table: it is cut from
the ticket branch, pushed for inspection and **never merged** into
`ticket/t69-distributed-tracing-research` or `origin/quint-spec`.
`docs/reference/documentation-contract.md` is untouched because
`docs/explanation/distributed-tracing.md` links inward only. Reserved numbers are decision
`0033` and follow-up tickets `T70` and `T71` only; other numbers are taken by sibling
tickets (`T60` holds decision `0030`), and no other number may be used.

## Steps

The spike (steps 9 and 10) is ordered **before** the ruling Stop (step 11) so that a
concrete exported trace — showing `traceparent` propagation through publish, pull and ack,
plus a span link on supersede or redelivery, along with what crossing the tokio owner-task
channel and `libpachinko` boundary actually looks like in Rust — informs the maintainer's
ruling on Options A to D and on service-side spans.

The adversarial reviews below use the harness and model `CONVENTIONS.md` §14 prints
(`codex exec -m gpt-6.2-sol`), as printed (no delta from §14).

1. **The worktree and the baseline.** Create the branch
   `ticket/t69-distributed-tracing-research` and its worktree from `origin/quint-spec`
   (`CONVENTIONS.md` §11), and run `just initialize` there (network, authorised by this
   step). Run `just check` on the untouched worktree and quote its last line as the
   baseline headed by the base commit (`<base> = origin/quint-spec`). If
   `origin/quint-spec` lacks `docs/explanation/prior-art.md`, `crates/pachinko/`,
   `docs/specs/pachinko.allium` or any other item "What exists today" names (beyond
   deliberate moves from newly merged tickets such as `T48`, `T51`, `T52` or `T60`), stop
   and ask the maintainer which base to use.
2. **The re-read.** Use the `plan-change` skill. Re-read every item under "What exists
   today" and "The tickets a change would touch" against `origin/quint-spec`, recording
   each as confirmed or corrected (noting whether `T48`, `T51`, `T52` or `T60` have merged
   since this ticket was drafted). Establish the unverified header-handling item: read
   pinned `axum` / `hyper` source (and confirm with an uncommitted scratch run against
   `target/debug/pachinko` after `just build` under `ai_tmp/`, if needed) for how the
   service currently handles an oversized or malformed custom HTTP header (such as
   `traceparent`). Quote what was read or observed in the hand-back; commit nothing from
   this step.
3. **Authorisation required (Stop 1): scope of reading, systems and the attachment
   point.** Before any external research starts, put these questions to the maintainer
   with a recommended answer for each:
   - **Attachment point:** the request says "stored with the pocket", whereas in
     `docs/specs/pachinko.allium`, `Supersede`, `DeferBehindHeldVersion`,
     `DropStalePublish`, `RequeueUnsettledRecord`, `SupersedeUnsettledHeldVersion`,
     `ConsumeAcked*` and `DeadLetterNacked*` act on records and on versions of a record
     (and a held record with a deferred version carries two versions at once). Ask whether
     the research and Options B/C/D should evaluate context attached to a **pocket**, a
     **record slot**, **one version of a record**, or compare all three (recommending
     comparing all three with per-version as the primary candidate).
   - **Standards and specifications to read:** confirm W3C Trace Context
     (`traceparent`/`tracestate`), W3C Baggage, W3C Trace Context protocol drafts for AMQP
     and MQTT, OpenTelemetry messaging semantic conventions, and CloudEvents'
     distributed-tracing extension, or add/drop any.
   - **Queues and brokers to survey:** confirm Kafka, RabbitMQ (AMQP 0-9-1 and 1.0), NATS
     JetStream, AWS SQS/SNS (message attributes and `AWSTraceHeader`), Google Pub/Sub,
     Azure Service Bus, Redis Streams/BullMQ, Celery, Sidekiq, Temporal, River and Oban,
     or add/drop any (and whether paid/Pro editions are in scope where relevant).
   - **Mapping of question 4 on nack:** point out that in `pachinko.allium`, a nacked
     version becomes a `DeadLetter` (`DeadLetterNacked*`) and is not redelivered, whereas
     redelivery of the same version occurs on release or lapse (`RequeueUnsettledRecord`)
     and a deferred newer version is queued separately (`*VersionQueueDeferred`); confirm
     that question 4 covers supersede, deferral, release/lapse redelivery and
     dead-lettering.
   - **Service-side spans (question 6):** confirm comparing service-only spans in
     `crates/pachinko` against spans emitted behind a new `libpachinko` effect trait
     (which needs a decision record first under invariant 2 and decisions `0003` and
     `0008`), beside Option C (no service spans).
   - **Inward-only links on `docs/explanation/distributed-tracing.md`:** confirm citing
     all external sources through `docs/explanation/prior-art.md`, leaving
     `docs/reference/documentation-contract.md` unchanged.

   Stop until the maintainer answers. Quote the answers in the hand-back, dated.
4. **The sources. Network, authorised by this step**, read-only, sending nothing about
   this repository. For each standard and each queue or broker confirmed at step 3, find
   the authority's own primary page (specification, draft, official documentation or
   official source repository) and answer the questions below from that page alone. Record
   in the hand-back the exact URL fetched, the date read and the quoted sentence or table
   row each answer rests on (noting if any fetch was truncated or summarised by the tool).
   Raw fetches and notes stay in `ai_tmp/` and are never committed.

   | Standard or system | Questions to answer from primary sources |
   | --- | --- |
   | W3C Trace Context (`traceparent` / `tracestate`) | Specification status/version; wire format, field widths and character rules; `tracestate` size/entry limits; validation and handling of malformed or untrusted headers; `trace-flags` sampling rules and mutation rules |
   | W3C Baggage | Specification status/version; header format; size, byte and member limits; propagation and security/privacy guidance for untrusted callers and intermediaries |
   | W3C Trace Context AMQP and MQTT drafts | Maturity/status of each draft; where `traceparent` and `tracestate` travel in AMQP and MQTT frames/properties; any intermediary or batch guidance |
   | OpenTelemetry messaging semantic conventions | Stability status; span kinds (`PRODUCER`, `CONSUMER`, `CLIENT`, `SERVER`, `INTERNAL`); the `create`, `publish` (or `send`), `receive`, `process` and `settle` operations; parent-child vs span links (single, batch publish, batch pull/receive, async processing, retries/redeliveries); required and recommended attributes; broker/intermediary guidance |
   | CloudEvents distributed-tracing extension | Status/maturity; extension attributes (`traceparent`, `tracestate`); HTTP binary vs structured content mode mapping; intermediary guidance |
   | Apache Kafka | Where trace context travels (record headers); whether the broker or official clients create spans; whether OpenTelemetry is first-class (built in) or an add-on; batch/compaction/retry notes if documented |
   | RabbitMQ (AMQP 0-9-1 and AMQP 1.0) | Where context travels (message headers / application properties); whether the broker or official clients create spans; whether OpenTelemetry is first-class or an add-on |
   | NATS JetStream | Where context travels (headers); whether the server or official clients create spans; whether OpenTelemetry is first-class or an add-on (including any server-side tracing feature) |
   | AWS SQS and SNS | Where context travels (`MessageAttributes`, `MessageSystemAttributes` / `AWSTraceHeader`, W3C vs X-Ray); whether the service or official SDKs create spans; whether OpenTelemetry is first-class or an add-on |
   | Google Cloud Pub/Sub | Where context travels (`attributes`); whether the service or official client libraries create spans; whether OpenTelemetry is first-class or an add-on |
   | Azure Service Bus | Where context travels (`ApplicationProperties`, `Diagnostic-Id`, `traceparent`); whether the service or official Azure SDKs create spans; whether OpenTelemetry is first-class or an add-on |
   | Redis Streams and BullMQ | Where context travels (stream fields / job options or metadata); whether Redis, BullMQ or official clients create spans; whether OpenTelemetry is first-class or an add-on (including BullMQ's telemetry hook if documented) |
   | Celery | Where context travels (task headers / broker headers); whether Celery core creates spans; whether OpenTelemetry is first-class or an add-on |
   | Sidekiq | Where context travels (job JSON payload/metadata); whether Sidekiq core creates spans; whether OpenTelemetry is first-class or an add-on |
   | Temporal | Where context travels (`Header` payloads / context propagators); whether Temporal Server or official SDKs create spans; whether OpenTelemetry is first-class or an add-on |
   | River | Where context travels (job metadata JSON / middleware); whether River creates spans; whether OpenTelemetry is first-class or an add-on (free vs Pro if documented) |
   | Oban | Where context travels (job `meta` map); whether Oban emits Telemetry or OpenTelemetry spans; whether OpenTelemetry is first-class or an add-on (free vs Pro if documented) |

   Any source that cannot be reached, or that is silent on a question, is recorded as "not
   verified" (or "not found" where pages read are silent) with what was tried. Nothing is
   filled from memory.
5. **The prior-art section.** Use the `review-docs` skill. Add one section to
   `docs/explanation/prior-art.md` after "Evidence for how a pocket is referenced" and
   before "What this page does not establish"; a suggested heading is
   `## Evidence for distributed tracing across queues and brokers`. It holds:
   - why the question exists, in two or three sentences, referencing the 2026-12-10
     request and linking `docs/specs/pachinko.allium` and
     `docs/explanation/distributed-tracing.md`;
   - a table of the confirmed standards and specifications from step 4, with status, key
     rules bearing on pachinko, whole-page link (never to a heading, per
     `docs/reference/documentation-contract.md`), date read and evidence grade;
   - a table of the confirmed queues and brokers from step 4: one row per system giving
     where the context travels, whether the broker/service or official client creates
     spans, whether OpenTelemetry is first-class (built in) or an add-on, whole-page
     primary-source link(s), date read and evidence grade — or "not verified";
   - a short synthesis answering question 3 ("Is OpenTelemetry first-class?" and the
     observed trend), strictly bounded to the verified rows and dates read;
   - what was not verified, in the section or under "What this page does not establish".

   Then reconcile the sentences the new section would make false: the introduction's
   survey dates and methods, "How to read the evidence" (if any new grade note is needed),
   "What this page does not establish" (including the "Nothing from another system was
   installed or run" bullet), and "Related pages" (adding
   `docs/explanation/distributed-tracing.md`). Do not regrade or reword earlier readings;
   report any conflict with an existing row in the hand-back. Keep another system's words
   strictly for that system and use pachinko's words for pachinko.
6. **The recommendation page.** Use the `review-docs` skill. Create
   `docs/explanation/distributed-tracing.md`, register it in `docs/manifest.yml` with
   `canonical_for: ["distributed_tracing"]` (`kind: "explanation"`,
   `audience: ["contributor", "maintainer", "operator", "agent"]`, `requires: []`), and
   link it from `docs/README.md` under `## Understand`. The page links **inward only**
   (zero `https://` URLs), citing every external specification and queue/broker through
   `docs/explanation/prior-art.md`. It covers:
   - **Current state:** `tracing` + `tracing-subscriber` (`fmt` to stderr, no OTel), opaque
     payloads, no headers/metadata on pockets or records, and T54's
     `#[serde(deny_unknown_fields)]` (`400 bad_request`), linking
     `docs/reference/http-api.md`, `docs/explanation/architecture.md` and
     `docs/specs/pachinko.allium`;
   - **Attachment point comparison** (per Stop 1): pocket vs record slot vs one version of
     a record (and whether shed entries carry context), mapped onto `pachinko.allium`'s
     rules;
   - **Options:** at least these four, plus any fifth option step 4 found (explicitly
     labelled as found by research), each with upsides, downsides and repo impact:
     - **(A) None:** callers place trace context inside the opaque base64 `payload` bytes
       (because T54 rejects unknown JSON fields);
     - **(B) Opaque metadata map:** a bounded, opaque key-value metadata map stored per
       record, per version or per pocket (per Stop 1) and returned on pull (and lease
       read);
     - **(C) First-class trace-context field:** a structured trace-context field stored
       with the pocket, record or version (per Stop 1) and returned on pull (and lease
       read), without pachinko emitting its own spans;
     - **(D) Option C plus service-side spans:** Option C plus spans pachinko emits for
       publish, pull, ack, nack, release and lapse/tick with messaging attributes,
       contrasting service-only spans in `crates/pachinko` with spans behind a new
       `libpachinko` effect trait (`AGENTS.md` invariant 2, decisions `0003` and `0008`,
       needing a decision record first);
   - **Executor's recommendation:** name one recommended option, clearly labelled as the
     executor's recommendation and never as a ruling;
   - **Questions 4 to 7 for the recommended shape:**
     - *Question 4 (supersede, deferral, redelivery and dead-lettering):* parent vs link
       and winning publish context across `Supersede`, `DeferBehindHeldVersion`,
       `DropStalePublish`, `RequeueUnsettledRecord` (release and lapse),
       `SupersedeUnsettledHeldVersion`, `ConsumeAcked*` and `DeadLetterNacked*`;
     - *Question 5 (batch publish and pull):* `POST /records` (many rows in one HTTP
       request) and `POST /consumers/{consumer_id}/pull` (many records in one batch) using
       span links per OpenTelemetry messaging semantic conventions;
     - *Question 6 (service-side spans and the effects boundary):* publish, pull, ack, nack,
       release and lapse/tick spans, crossing the tokio mpsc owner-task boundary
       (`crates/pachinko/src/actor.rs`), decision 0019's throughput sensitivity, and the
       `libpachinko` effect-trait boundary;
     - *Question 7 (wire format, validation, limits and sampling):* W3C HTTP headers vs
       stored JSON context field vs both (including how batch publish and batch pull carry
       per-record context), size/count bounds alongside `--max-body-bytes` and
       `NeverRefusedForCapacity`, validating untrusted caller-supplied `traceparent` /
       `tracestate` / `baggage` on an unauthenticated service (`400 bad_request` vs
       ignore/reset vs pass-through, and interaction with decision `0025`), and sampling.

   Run `just check-docs`.
7. **Adversarial review of the plan and research (`CONVENTIONS.md` §14, checkpoint
   T69-1).** Run both lenses (`conformance` and `breakage`) with `codex exec -m gpt-6.2-sol`
   over `docs/explanation/prior-art.md`, `docs/explanation/distributed-tracing.md`,
   `docs/manifest.yml`, `docs/README.md` and the hand-back's source list.
   - **Breakage lens (network authorised by this step for URL re-reads alone):**
     re-fetches every cited URL in `docs/explanation/prior-art.md` and reports any row
     whose claim the primary page does not support, any system-wide generalisation lacking
     per-system evidence, any link to a heading, any outward link on
     `docs/explanation/distributed-tracing.md`, any unsourced claim, and any statement
     about `pachinko.allium` or `crates/` that disagrees with the tree. A row re-read and
     upheld may carry the `second reader` grade; if no reviewer could reach the network,
     record that in the hand-back and keep every row at `one reader`.
   - **Conformance lens:** checks both pages against Stop 1's confirmed scope, all seven
     questions of the maintainer's request, Options A to D, borrowed-word hygiene,
     `docs/reference/documentation-contract.md`, and that no prose reads as a ruling.

   Triage and apply valid fixes per `CONVENTIONS.md` §14 (running a second round if any
   high finding is valid), rerun `just check-docs`, and record verdicts in
   `ai_tmp/review/T69-1/verdicts.md` and in the hand-back.
8. **Authorisation required (Stop 2): the outward links.** Commit the reviewed pages on
   `ticket/t69-distributed-tracing-research`. `docs/explanation/prior-art.md` adds
   `https://` links that offline `just check` does not resolve. Ask the maintainer whether
   to run `just check-links-online` (network), with a recommendation. If authorised, run
   it and quote its result; if not, record in the hand-back that it was not run.
9. **Authorisation required (Stop 3): the spike's scope.** Before writing any spike code
   or fetching any crate, put the spike proposal to the maintainer with a recommended
   answer for each item:
   - **Branch, push and non-merge rule:** cut `spike/t69-trace-propagation` from
     `ticket/t69-distributed-tracing-research`, push `spike/t69-trace-propagation` to
     `origin` for inspection (explicitly authorised here), and never merge it.
   - **What the spike covers:** propagating a `traceparent` through publish, pull and ack
     in the Rust service, and showing the exported trace — including a span link on
     supersede or redelivery (and batch pull/publish if included).
   - **Crates added on the spike branch only:** the exact crate list and versions proposed
     for `spike/t69-trace-propagation` (confirming compatibility with `rustc 1.99.1`,
     `tracing 0.1.44` and `axum 0.8.9`, and confirming zero dependency changes on the
     ticket branch).
   - **Exporter:** an in-memory or stdout exporter (recommending an in-memory exporter
     dumped deterministically by a spike test or example, with **no** collector, Docker
     container or external tool installed or run unless explicitly authorised here).
   - **Network access to fetch crates:** explicit authorisation for `cargo` on the spike
     branch to reach crates.io to fetch the spike's dependencies.

   Stop until the maintainer answers. Quote the answers in the hand-back, dated.
10. **The spike (`spike/t69-trace-propagation`).** Cut `spike/t69-trace-propagation` from
    the current head of `ticket/t69-distributed-tracing-research` (in a separate worktree
    or clean branch checkout so the ticket branch stays untouched). Implement the scope
    authorised at Stop 3:
    - carry a `traceparent` through publish, pull and ack in `crates/pachinko` (and minimal
      throwaway plumbing in `crates/libpachinko` if part of Stop 3's scope);
    - emit and capture the trace using the approved in-memory or stdout exporter,
      including a span link on supersede or redelivery;
    - do not gate the spike on `just check` and do not install or run a collector or
      Docker unless Stop 3 explicitly authorised it;
    - commit on `spike/t69-trace-propagation`, push `spike/t69-trace-propagation` to
      `origin` (as authorised at Stop 3; never merge), and return to
      `ticket/t69-distributed-tracing-research`.

    Record the spike commit SHA, the crates added on the spike branch, the lessons learned
    (owner-task channel crossing, `libpachinko` seam friction, validation edge cases), and
    the **quoted trace output** headed by the spike commit SHA in this ticket's hand-back
    notes.
11. **Authorisation required (Stop 4): the maintainer's ruling on the options.** Commit
    the hand-back update on `ticket/t69-distributed-tracing-research`, and present to the
    maintainer:
    - the prior-art summary, what could not be verified, and the verified answer to
      question 3;
    - Options A to D (and any fifth option found by research), with consequences for
      pachinko and the executor's labelled recommendation;
    - the spike's commit SHA, quoted trace output and practical findings;
    - these questions, with a recommended answer for each and none assumed:
      1. which option (A, B, C, D or another — and under D, service-only spans in
         `crates/pachinko` vs a `libpachinko` effect trait);
      2. if B, C or D, the attachment point (pocket, record slot or version of a record,
         and whether shed entries carry context);
      3. supersede, deferral, redelivery and dead-letter span relationships (question 4);
      4. batch publish and batch pull link representation (question 5);
      5. wire format, untrusted `traceparent` validation, size limits and sampling
         (question 7);
      6. whether to write decision `0033` (`docs/decisions/0033-<slug>.md`, plus its
         `docs/manifest.yml` and `docs/decisions/README.md` rows) now in T69 or leave it
         to the follow-up ticket(s);
      7. whether to draft follow-up ticket(s) under reserved ids `T70` (and `T71` if
         split), and how they order against `T48`, `T51`, `T52` and `T60`.

    Stop until the maintainer answers. Quote the ruling in the hand-back, dated. If the
    ruling asks for decision `0033` now, write `docs/decisions/0033-<slug>.md`, register it
    in `docs/manifest.yml` and `docs/decisions/README.md`, and run `just check-docs`. An
    answer naming an unresearched design is recorded and stopped on again.
12. **Authorisation required (Stop 5): the follow-up tickets drafted from the ruling.**
    Under the Stop 4 ruling, write in the hand-back the re-read list of every file and
    layer a follow-up would change (`docs/specs/pachinko.allium`, `quint/pachinko.qnt`,
    `crates/libpachinko/`, `crates/pachinko/`, `double/`, `docs/reference/http-api.md`,
    `docs/reference/testing.md`, `docs/explanation/security-model.md`, and any decision
    record; empty with an explanation if Option A or deferred was chosen). If Stop 4 asked
    for follow-up tickets, draft `tickets/T70-<slug>.md` (and `tickets/T71-<slug>.md` if
    two) using no other ticket numbers, add their rows to `tickets/README.md`, commit on
    the ticket branch, and put the drafted tickets to the maintainer for approval (scope,
    dependencies on `T48`/`T51`/`T52`/`T60`, and wording). If Stop 4 asked for no
    follow-up ticket files, commit the hand-back list and confirm at Stop 5 that no
    `T70`/`T71` files are to be written. Stop until the maintainer answers; quote the
    answer in the hand-back, dated.
13. **Close.** Run `git fetch origin` (network, authorised by this step; if the clone uses
    a narrow fetch refspec, fetch both `origin/quint-spec` and
    `origin/spike/t69-trace-propagation`) and merge `origin/quint-spec` (`CONVENTIONS.md`
    §11: the remote-tracking branch as that fetch left it, never a local branch). If the
    merge changed `docs/explanation/prior-art.md`, `docs/manifest.yml`, `docs/README.md`,
    `tickets/README.md` or any item under "What exists today" / "The tickets a change
    would touch", reconcile the edited pages and note moved facts in the hand-back. Set
    `status: done` here and in `tickets/README.md`, complete the hand-back notes (each
    quoted output headed by its commit), and confirm no scratch or probe file is tracked.

    **Adversarial review** (`CONVENTIONS.md` §14, checkpoint T69-2): the whole diff
    against `origin/quint-spec`, both lenses (`codex exec -m gpt-6.2-sol`), recording
    verdicts in `ai_tmp/review/T69-2/verdicts.md` and in the hand-back. Verify: no text
    treats a recommendation as a ruling before Stop 4; no claim about another system lacks
    its primary source; `docs/explanation/distributed-tracing.md` carries zero outward
    links; no path under `docs/specs/`, `crates/`, `quint/`, `double/`, `Cargo.toml` or
    `Cargo.lock` changed on the ticket branch; `origin/spike/t69-trace-propagation` exists
    and is not an ancestor of `HEAD`; no reserved number other than `0033`, `T70` and
    `T71` was used; and every shell fence passes `scripts/shell_fences.py`. Triage and
    apply valid fixes per §14 (second round if any high finding is valid).

    Use the `project-check` skill, run the Verification commands below (including
    `just check`), and requote every Verification output at the resulting commit.

    **Authorisation required:** pushing the final branch commits and opening the pull
    request are each asked for separately (and never merge).

## Acceptance criteria

- The baseline line of `just check` on untouched `origin/quint-spec` is quoted, headed by
  its commit.
- Every item under "What exists today" and "The tickets a change would touch" is recorded
  as confirmed or corrected, and the unverified header-handling item is answered from
  pinned source (and a scratch run if needed).
- The maintainer's Stop 1 answers (attachment point, standards, queues/brokers, question 4
  nack mapping, question 6 comparison, inward-only links) are quoted and dated, and no
  external fetch or handbook edit occurred before Stop 1.
- Every confirmed standard and every confirmed queue or broker appears in the new section
  of `docs/explanation/prior-art.md` with where context travels, who creates spans,
  whether OpenTelemetry is first-class or an add-on, whole-page primary-source URL(s) and
  date read, or "not verified"; no claim rests on a secondary source or recollection.
- `docs/explanation/prior-art.md`'s introduction, "How to read the evidence", "What this
  page does not establish" and "Related pages" are reconciled and true of the page as it
  now stands.
- `docs/explanation/distributed-tracing.md` exists, is registered in `docs/manifest.yml`
  with its own `canonical_for` topic, is linked from `docs/README.md`, carries zero
  outward `https://` links, sets out Options A to D (plus any found option labelled as
  found), names the executor's recommendation (labelled as a recommendation, never as a
  ruling), answers questions 4 to 7 mapped onto `pachinko.allium`'s rules, and keeps
  borrowed terms ("message", "producer") strictly for other systems.
- `just check-links-online` ran with Stop 2 authorisation and its output is quoted, or the
  hand-back records that it was not run.
- Stop 3 authorised the spike's scope, crates, exporter and network fetch before any spike
  code was written, and no collector or Docker ran without explicit authorisation.
- `spike/t69-trace-propagation` exists on `origin`, is **not** an ancestor of the ticket
  branch's `HEAD`, carries a `traceparent` through publish, pull and ack in the Rust
  service, and demonstrates the resulting trace (including a span link on supersede or
  redelivery) using an in-memory or stdout exporter, with its quoted output in the
  hand-back headed by the spike commit SHA.
- The maintainer's Stop 4 ruling is quoted and dated in the hand-back, and nothing before
  Stop 4 chose an option.
- Decision `0033` (with `docs/manifest.yml` and `docs/decisions/README.md` entries) exists
  only if Stop 4 asked for it now; follow-up tickets `T70` and/or `T71` (with
  `tickets/README.md` rows) exist only if asked at Stop 4 and approved at Stop 5; no other
  decision or ticket number was used.
- `git diff --no-renames --name-only origin/quint-spec...HEAD` touches no path under
  `docs/specs/`, `crates/`, `quint/`, `double/`, `Cargo.toml` or `Cargo.lock`, and no path
  outside Files touched for the branch taken.
- Both adversarial reviews (step 7 and step 13, `CONVENTIONS.md` §14, `gpt-6.2-sol`) ran,
  and every valid finding is fixed or handed back.
- The closing fetch and merge of `origin/quint-spec` ran, Verification was rerun and
  requoted at the resulting commit, `just check` ends with
  `All checks passed and the worktree is unchanged.`, and `git status --short` prints
  nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). Set
`base=origin/quint-spec`, as step 13's fetch left it, and confirm
`refs/remotes/origin/spike/t69-trace-propagation` was fetched at step 13. Use the heading
step 5 chose if it differs from the suggested one below. Set `decision_0033` and
`followups` for the branch taken, as the comment above them says, and quote the values
used.

```bash
set -o pipefail
base=origin/quint-spec
just check-docs; echo "exit $?"
# positive control: the diff against the base is read and names this ticket (exit 0)
git diff --no-renames --name-only "${base}...HEAD" | rg -c -F 'tickets/T69-distributed-tracing-research.md'; echo "exit $?"
# new prior-art section heading is found and the diff names prior-art.md (each exit 0)
rg -c '^## Evidence for distributed tracing across queues and brokers' docs/explanation/prior-art.md; echo "exit $?"
git diff --no-renames --name-only "${base}...HEAD" | rg -c -F 'docs/explanation/prior-art.md'; echo "exit $?"
# new recommendation page exists, is in the diff, is registered in docs/manifest.yml,
# and is linked from docs/README.md (each exit 0)
if test -f docs/explanation/distributed-tracing.md; then echo "exit 0"; else echo "exit 1"; fi
git diff --no-renames --name-only "${base}...HEAD" | rg -c -F 'docs/explanation/distributed-tracing.md'; echo "exit $?"
rg -c -F '"path": "explanation/distributed-tracing.md"' docs/manifest.yml; echo "exit $?"
rg -c -F 'explanation/distributed-tracing.md' docs/README.md; echo "exit $?"
# outward-link guard on distributed-tracing.md: positive control shows prior-art.md carries
# outward links (exit 0); distributed-tracing.md must carry none (rg exits 1 -> "exit 0")
rg -c 'https?://' docs/explanation/prior-art.md; echo "exit $?"
outward=$(rg -n 'https?://' docs/explanation/distributed-tracing.md)
outward_rc=$?
printf '%s\n' "$outward"
if [ "$outward_rc" -eq 1 ] && [ -z "$outward" ]; then echo "exit 0"; else echo "exit 1"; fi
# protected-path check: specification, crates, Quint model, double, Cargo.toml and
# Cargo.lock are untouched on the ticket branch. Read the diff into a file first so a
# failed git read cannot pass as "no match": both lines must print "exit 0"
mkdir -p ai_tmp && git diff --no-renames --name-only "${base}...HEAD" -- docs/specs crates quint double Cargo.toml Cargo.lock >| ai_tmp/t69-protected.txt
prot_rc=$?
echo "git diff: exit $prot_rc"
if [ "$prot_rc" -eq 0 ] && [ ! -s ai_tmp/t69-protected.txt ]; then echo "exit 0"; else echo "exit 1"; fi
# allowed-paths check: set decision_0033 to the exact escaped path (for example
# 'docs/decisions/0033-slug\.md') only if Stop 4 asked for decision 0033 now, and set
# followups to the exact escaped path(s) of T70/T71 joined by "|" only if asked at Stop 4
# and approved at Stop 5; leave both empty otherwise
decision_0033=''
followups=''
allowed='docs/explanation/prior-art\.md|docs/explanation/distributed-tracing\.md|docs/manifest\.yml|docs/README\.md|tickets/README\.md|tickets/T69-distributed-tracing-research\.md'
if [ -n "$decision_0033" ]; then allowed="${allowed}|docs/decisions/README\.md|${decision_0033}"; fi
if [ -n "$followups" ]; then allowed="${allowed}|${followups}"; fi
git diff --no-renames --name-only "${base}...HEAD" >| ai_tmp/t69-names.txt
names_rc=$?
echo "git diff: exit $names_rc"
if [ "$names_rc" -eq 0 ] && [ -s ai_tmp/t69-names.txt ]; then echo "exit 0"; else echo "exit 1"; fi
if [ "$names_rc" -eq 0 ] && [ -s ai_tmp/t69-names.txt ]; then
  rg -n -v "^(${allowed})\$" ai_tmp/t69-names.txt
  extra_rc=$?
  if [ "$extra_rc" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
else
  echo "exit 1"
fi
# spike branch check: origin/spike/t69-trace-propagation exists (fetched at step 13) and
# is not an ancestor of HEAD (merge-base exits 1 -> "exit 0"; exit 0 means merged, exit >=2
# means missing ref or git error)
spike_ref='refs/remotes/origin/spike/t69-trace-propagation'
spike_sha=$(git rev-parse --verify "${spike_ref}^{commit}")
spike_rc=$?
printf 'spike_ref=%s sha=%s (exit %s)\n' "$spike_ref" "$spike_sha" "$spike_rc"
if [ "$spike_rc" -eq 0 ] && [ -n "$spike_sha" ]; then echo "exit 0"; else echo "exit 1"; fi
if [ "$spike_rc" -eq 0 ] && [ -n "$spike_sha" ]; then
  git merge-base --is-ancestor "$spike_sha" HEAD
  anc_rc=$?
  if [ "$anc_rc" -eq 1 ]; then echo "not-ancestor: exit 0"; else echo "not-ancestor: exit 1 (merge-base rc=${anc_rc})"; fi
else
  echo "not-ancestor: exit 1"
fi
just check; echo "exit $?"
status_out=$(git status --short) && [ -z "$status_out" ]; echo "exit $?"
```

## Open points

- **Attachment point (pocket vs record slot vs one version of a record):** put to the
  maintainer at Stop 1 (step 3) and ruled at Stop 4 (step 11).
- **Standards and systems to survey:** confirmed at Stop 1 (step 3).
- **The option itself (A, B, C, D or an option found by research):** ruled at Stop 4
  (step 11), informed by both the research and the spike.
- **Supersede, deferral, redelivery and dead-letter span relationships (question 4):**
  ruled at Stop 4 (step 11).
- **Batch publish and batch pull span links (question 5):** ruled at Stop 4 (step 11).
- **Service-side spans and whether `libpachinko` gains a tracing effect trait
  (question 6):** ruled at Stop 4 (step 11); a new kind of effect in `libpachinko` needs
  a decision record before any library code (`AGENTS.md` invariant 2, decisions `0003` and
  `0008`).
- **Wire format, validation of untrusted `traceparent` / `tracestate` / `baggage`, size
  limits and sampling (question 7):** ruled at Stop 4 (step 11).
- **Spike scope, compatible OpenTelemetry crate versions on `rustc 1.99.1` /
  `tracing 0.1.44` / `axum 0.8.9`, and exporter choice:** confirmed at Stop 3 (step 9).
- **Whether decision `0033` is written in T69 or in a follow-up, and whether `T70` and
  `T71` are drafted here:** settled at Stop 4 (step 11) and Stop 5 (step 12).
- **Ordering against in-flight tickets `T48`, `T51`, `T52` and `T60`:** none has merged on
  `origin/quint-spec` at `6778e9b`; any follow-up ticket orders itself against whichever
  are still open at Stop 4 / Stop 5.

## Hand-back notes
