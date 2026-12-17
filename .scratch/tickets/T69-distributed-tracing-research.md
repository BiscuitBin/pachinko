---
id: T69
title: "Research distributed tracing through pachinko, prototype trace propagation in a spike, and put the options to the maintainer"
status: done
depends_on: []
parallel_with: []
branch: ticket/t69-distributed-tracing-research
estimated_size: L
---

# T69: Research distributed tracing through pachinko, prototype trace propagation in a spike, and put the options to the maintainer

> **Scope cut (2026-12-15):** on 2026-12-15 the maintainer cut `T69` back to its research
> results (`docs/explanation/prior-art.md`), withdrawing
> `docs/explanation/distributed-tracing.md` and
> `docs/decisions/0033-distributed-tracing-context-propagation.md` (both remain readable at
> `1bdc169`), and added `tickets/T71-review-tracing-research.md` to review the results
> (with `tickets/T70-trace-context-propagation.md` held as a draft on `T71`). The plan text
> below describes the original scope; see the 2026-12-15 scope-change entry in the
> hand-back.

## Context

`pachinko` is an in-memory queue of pockets served over HTTP/1.1 with JSON bodies
(`docs/specs/pachinko.allium`, `docs/reference/http-api.md`). Publishers write keyed,
ranked records with opaque byte payloads into pockets; consumers lease one pocket at a
time, pull bounded batches of its oldest queued records, and ack, nack, renew or release
under the lease. Today nothing carries distributed trace context across the queue from a
publishing service to a consuming service, and the service emits only formatted log lines
to standard error.

### The maintainer's request and standing authorisations (2026-12-10)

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

On the same day (2026-12-10), the maintainer set these operational choices for T69:

- **Base and branch:** the base is `origin/quint-spec` at `6778e9b`, where the manager's
  baseline `just check` ended `All checks passed and the worktree is unchanged.` The
  branch `ticket/t69-distributed-tracing-research` and its worktree already exist.
- **Standing push authority for the ticket branch:** the maintainer authorised, on
  2026-12-10, **every push to `ticket/t69-distributed-tracing-research`, with no
  force-push, including the closing push** (not limited to Stops). Pushing the spike
  branch `spike/t69-trace-propagation` stays separately asked for at Stop 3 (naming its
  `<fork sha>`). **Opening a pull request and merging are each separately asked for.**
- **Reserved numbers:** `0033` (conditional decision record) and `T70` and `T71`
  (conditional follow-up tickets) are the numbers allotted by the maintainer. At the Stop
  that would write any of them, fetch `origin/quint-spec` first and check that each number
  is still free; report any collision to the maintainer and never renumber on your own.

This ticket is research plus a throwaway spike. On the ticket branch
`ticket/t69-distributed-tracing-research` it rules nothing and changes no behaviour, no
specification, no crate code, no Quint model, no Python double, no `Cargo.toml` and no
`Cargo.lock`. It confirms scope, attachment point and shed-retention questions with the
maintainer, reads primary sources, records what they say in
`docs/explanation/prior-art.md`, writes the best-practice synthesis, options and design
trade-offs (with a clearly labelled executor recommendation) in a new inward-only handbook
page `docs/explanation/distributed-tracing.md`, proves trace propagation in a throwaway
prototype on a separate spike branch `spike/t69-trace-propagation` (cut from the Stop 2
ticket head, pushed only if Stop 3 authorises pushing it, and never merged), puts the
options and spike evidence to the maintainer for a ruling, and records the ruling in the
hand-back. It writes decision `0033` only if the ruling asks for a decision record now,
and commits follow-up tickets (`T70`, `T71`) only after the maintainer approves their
drafted text at Stop 5.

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
  `crates/pachinko/src/serve.rs`. It creates no `tracing::span!` anywhere and extracts no
  trace header. `crates/libpachinko/Cargo.toml` has no `tracing` dependency (its only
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
  - In `crates/libpachinko/src/`, `Publication` (`queue/types.rs`) carries `pocket_key`,
    `record_key`, `rank` and `payload`; `HeldRecord` (`ids.rs`) carries `key`, `rank` and
    `payload`; `MarkedRecord` (`ids.rs`) carries `key`, `rank`, `payload` and `mark`;
    `RecordView` (`records.rs`) carries `key`, `rank`, `payload`, `position` and
    `status`; `PullOutcome::Batch` (`queue/types.rs`) and `LeaseView` (`queue/types.rs`)
    carry `pocket_key` beside their records. None carries metadata or trace context.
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
    does not read with `400 bad_request`, naming the unknown field and applying nothing;
    on `POST /records`, a 0-based `records[n]` path appears only for an unknown field
    inside a row (`BatchRow`), whereas an unknown field on the batch envelope
    (`BatchBody`) is refused without a row index. That bears directly on Option A (callers
    cannot pass ad-hoc top-level JSON fields alongside `rank` and `payload`; they must
    embed trace context inside the opaque base64 `payload` bytes) and Option B (an opaque
    metadata map requires an explicit schema addition).
  - Request-shape limits and HTTP header handling (`crates/pachinko/src/config.rs`,
    `crates/pachinko/src/http.rs`, `docs/reference/http-api.md`,
    `docs/explanation/security-model.md`): `--max-body-bytes` (16 MiB), `--max-batch-rows`
    (1,000), `--max-payload-bytes` (1 MiB) and `--request-timeout-ms` (30,000 ms). The
    service extracts no trace header. `BoundedJson` in `crates/pachinko/src/http.rs` reads
    `Content-Length` before buffering the body up to `--max-body-bytes` and then delegates
    to `axum`'s `Json` extractor, which checks `Content-Type` (alongside `hyper`'s
    HTTP/1.1 framing).
- **Mapping questions 4 and 5 onto `docs/specs/pachinko.allium` (and why the attachment
  point and shed retention are open).** The module declares three surfaces — `Publishing`,
  `Consuming` and `Timekeeping` — and these named rules govern the lifecycle of a version:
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
      across many keys and pockets. A consumer that loses a pull reply (client disconnect
      or `408 request_timeout`) can recover its `lease_id` and held set via
      `GET /consumers/{consumer_id}/lease` **only if the pull took effect and while its
      lease is still active**; if the caller disconnected before the owner task handled
      the pull, the owner skips it (`crates/pachinko/src/actor.rs`): when that pull would
      have claimed a new lease, no lease is granted and the lease read answers `204` (as it
      also does once a lease has ended, `docs/reference/http-api.md`); when the consumer
      already held an active lease, the skipped pull changes nothing and the lease read
      answers `200` with the existing held set, so a `200` does not show that the lost pull
      took effect.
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
  - *Shed-queue ruling (`tickets/T39-decide-q2-q6.md`, `status: deferred`):* on 2026-11-24
    the maintainer ruled on question 2: "An operator lists both shed queues, read-only.
    There is no replay and no consuming." (`SupersededRecord.reason` and
    `DeadLetter.nacked_by` stay because the listing shows them; T39 was deferred on
    2026-12-04 until after the MVP.) Whether `SupersededRecord` and `DeadLetter` should
    also carry trace context for that read-only operator listing is asked at Stop 1 and
    analysed across the options.
  - *Why the attachment point is open:* The maintainer's request says "a context field
    stored with the pocket and returned on pull". In `docs/specs/pachinko.allium`, however,
    a pocket holds many records from potentially unrelated publishing requests, and a held
    record with a deferred version carries two versions simultaneously; supersede, defer,
    drop-stale, requeue and dead-letter act on records and on versions of a record, not on
    pockets. Whether context attaches to a **pocket**, a **record slot**, or **one version
    of a record** (and whether shed entries carry it) is therefore put to the maintainer
    at Stop 1 (step 3) and never settled in advance.
- **Effects boundary, pure outcomes, runtime and dependency policy.**
  - `AGENTS.md` invariant 2, `docs/decisions/0003-effects-behind-traits.md` and
    `docs/decisions/0008-std-library.md`: `libpachinko` performs no effect itself. The six
    named effects are the clock, randomness, the filesystem, the network, the environment
    and threads; two effect traits exist (`Clock` in `crates/libpachinko/src/clock.rs` and
    `LeaseIds` in `crates/libpachinko/src/lease_ids.rs`), alongside the `PocketRecords`
    store seam (`crates/libpachinko/src/records.rs`). Adding a new kind of effect in
    `libpachinko` — such as emitting spans through a library trait — requires:
    - under **decision `0003`**: a decision record first, a trait named by the
      specification, a deterministic fake beside it in `libpachinko`, and the real adapter
      in `pachinko`;
    - under **decision `0008`**: the effect must be banned in `libpachinko` — either via
      a `crates/libpachinko/clippy.toml` `disallowed-methods`/`disallowed-types` entry
      (for an API) or via a crate ban in `scripts/check-effects.sh` (for a crate) —
      **plus** a fixture line in `tests/fixtures/effects-violation/` that proves the ban
      fires.
    By contrast, service-only instrumentation in `crates/pachinko` driven by
    `libpachinko`'s pure outcomes needs no library effect trait (`crates/pachinko/src/actor.rs`
    already logs ticks from `TickReport`), though `PublishOutcome::Superseded` currently
    folds two rules (`Supersede` and `DeferBehindHeldVersion`) into one variant and
    `Queue::release` / `TickReport` do not surface per-record `Freed` transitions, so
    rule-level spans in the service may need richer pure outcome data.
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
  - `lychee.toml` sets `cache = true` and `accept = [200, 204, 206, 429]`;
    `just check-links-online` checks the whole repository under that config.
  - `docs/project/purpose-and-scope.md` explicitly keeps persistence, authentication and
    TLS out of scope ("No persistence, authentication or TLS").

**Not verified when this ticket was written:** what `axum` 0.8.9 / `hyper` 1.12.0 answers
to a request carrying an oversized or syntactically malformed custom HTTP header (such as
an oversized `traceparent` or `tracestate` header), and which exact OpenTelemetry Rust
crate versions build cleanly against `rustc 1.99.1`, `tracing 0.1.44` and `axum 0.8.9` for
the spike branch. Step 2 establishes the header behaviour offline from the local cargo
registry (building with `just build` after step 1's warm `just initialize` if a scratch
probe is run, or deferring the probe to after Stop 1 if a build would need to download);
crate compatibility for `spike/t69-trace-propagation` remains a hypothesis until the spike
build passes after Stop 3.

### Nothing here about another system or specification is evidence yet

Every specification, draft, standard, broker, task queue, SDK limit and outside
terminology mentioned anywhere in this ticket is a **lead for step 4 to verify**, never an
established fact. Nothing about W3C Trace Context, W3C Baggage, the W3C AMQP/MQTT drafts
(or their maturity/status), OpenTelemetry messaging semantic conventions, OpenTelemetry
SDK span-link limits, CloudEvents, Kafka, RabbitMQ (AMQP 0-9-1 or 1.0), NATS JetStream,
AWS SQS, AWS SNS, Google Pub/Sub, Azure Service Bus, Redis Streams, BullMQ, Celery,
Sidekiq, Temporal, River or Oban has been checked in phase 1. The rules for step 4's
research:

- **Every claim about another system or specification cites its primary source:** the
  standards body's specification or draft (W3C, OpenTelemetry, CloudEvents, OASIS), the
  product's official documentation, changelog/release notes, or official source
  repository, recording the exact URL fetched, the date read, and a quoted sentence or
  table row. **One primary source per claim is allowed** (injection, transit/storage,
  extraction, span emission, and release date may each cite its own authoritative page or
  source file for the named version or official client). Blog posts, forum answers,
  third-party tutorials, secondary summaries and assistant recollection are not sources.
- **No summary-only claims.** A claim seen only through a tool's summary rather than
  direct primary-page text stays "not verified".
- **A claim that cannot be sourced is reported as unverified, never asserted.** Anything a
  source is silent on or that cannot be reached goes into the hand-back with what was
  tried and into `docs/explanation/prior-art.md` as "not found" (pages read are silent) or
  "not verified" (source unreachable or unanswered), in the page's existing sense.
- **This ticket gives no URLs.** The executor locates each authority's own page at step 4
  and records the exact URL fetched. A URL typed from memory is the same defect as a fact
  typed from memory.
- **One system's statement is that system's alone.** Whether queues agree is unknown until
  they are read; never assert "brokers do X" without naming each verified system behind
  the statement. A trend claim requires dated changes from primary changelogs or release
  notes; a single dated survey supports only "observed on `<date>`".
- **Fetching needs the network.** Step 4's reads (and step 7's breakage-reviewer re-reads
  of new or changed citations) are authorised read-only steps that send nothing about this
  repository.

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
- **T39 (`tickets/T39-decide-q2-q6.md`, `status: deferred`):** carries the 2026-11-24
  ruling that an operator lists both shed queues read-only with no replay and no
  consuming, which informs whether `SupersededRecord` and `DeadLetter` retain trace
  context.

### Risks (`CONVENTIONS.md` §13)

- **A claim from memory in a handbook page.** `docs/explanation/prior-art.md` is valuable
  only while every row traces to a primary source read on a stated day. Every row of the
  new section carries its whole-page URL(s) and date read, or says "not verified".
- **A borrowed word.** `docs/specs/pachinko.allium` and `docs/project/terminology.md` fix
  this project's vocabulary: `Record` ("Never message"), `Publisher` ("Never producer"),
  `Consumer` ("Never holder, subscriber or worker") and `Dead letter` ("Never poison
  message"). Whatever terms outside specifications and queues use (a lead verified at step
  4), both `docs/explanation/prior-art.md` and `docs/explanation/distributed-tracing.md`
  keep another system's or specification's words strictly for that system or
  specification, use pachinko's words for pachinko, and add no domain word.
- **An assumed attachment point or shed-retention policy.** The maintainer's request says
  "stored with the pocket", while `pachinko.allium`'s supersede, defer, drop-stale,
  requeue and dead-letter rules act on records and versions of a record. Assuming
  pocket-level, record-level, version-level or shed-queue behaviour before Stop 1 is the
  defect step 3 prevents.
- **Treating nack as redelivery.** In `pachinko.allium`, a nacked version becomes a
  `DeadLetter` at lease end (`DeadLetterNacked*`) and is never redelivered; redelivery of
  an unsettled version happens on release or lapse (`RequeueUnsettledRecord`), while a
  newer version deferred behind a nacked or acked version is queued as a new version
  (`*VersionQueueDeferred`). Confusing the two would mis-specify span links and parents.
- **An unsupported trend claim.** Counting first-class OpenTelemetry support on one day
  establishes a snapshot ("observed on `<date>`"), not a trend; claiming a trend requires
  dated changelog/release-note evidence from primary sources.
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
- **Spike leakage onto the ticket branch, into `libpachinko` effects, or outside the
  worktree.** Prototype code and OpenTelemetry crates stay strictly on
  `spike/t69-trace-propagation` in its own worktree with its own `target/`, never merged
  into `ticket/t69-distributed-tracing-research` or `origin/quint-spec`. The spike adds no
  effect trait and no telemetry call to `libpachinko` (at most pure opaque context data if
  named at Stop 3). A default `cargo` fetch writes to shared `~/.cargo/registry`
  (`CARGO_HOME`), which is outside the worktree; Stop 3 either keeps `CARGO_HOME` inside
  the spike worktree or obtains explicit approval for the shared registry. Installing or
  running a collector, Docker container or anything else outside the worktree requires
  explicit maintainer authorisation.
- **A toy spike that fakes propagation.** Hardcoding trace IDs, sharing ambient in-process
  span state between publisher and consumer, or bypassing the HTTP + owner-task path would
  prove nothing; step 10 commits first, confirms a clean worktree, then runs independently
  scoped clients over HTTP and the owner task with real pull-reply extraction,
  programmatic assertions on trace IDs / parent IDs / links, a distinct supersede or
  redelivery context, and a no-context control.
- **Untrusted caller input on an unauthenticated service.** Because the service has no
  authentication (`docs/project/purpose-and-scope.md`, `docs/explanation/security-model.md`),
  caller-supplied `traceparent`, `tracestate`, `baggage` or metadata are untrusted input
  that can cause unbounded retained memory (especially alongside `NeverRefusedForCapacity`),
  forced trace sampling / backend amplification, PII/secret leakage through baggage, or
  malformed attribute injection.
- **Unmeasured throughput and memory cost.** Decision 0019 showed a per-request `INFO` log
  cost a third of publish throughput; a small throwaway spike proves trace shape and API
  ergonomics, not production throughput or RSS overhead, and the recommendation page says
  so honestly.
- **Adding a new effect kind to `libpachinko` without a decision record or ban probe.**
  Under `AGENTS.md` invariant 2 and decisions `0003` and `0008`, emitting spans behind a
  `libpachinko` effect trait requires a decision record first, a spec-named trait with a
  deterministic fake and service adapter, and a ban in `libpachinko` (either a
  `crates/libpachinko/clippy.toml` `disallowed-*` entry or a crate ban in
  `scripts/check-effects.sh`) plus a fixture line in `tests/fixtures/effects-violation/`
  proving the ban fires.
- **Number collisions and tickets in flight.** `T48`, `T51`, `T52` and `T60` are `todo` on
  `origin/quint-spec` and sibling tickets run beside T69; step 2, Stops 4 and 5 (each
  fetching `origin/quint-spec` first to verify `0033`, `T70`, `T71` are free), and step
  13's closing merge reconcile any moved state.
- **The network at authorised steps, none in `just check`.** Step 1 (`just initialize`) is
  the only pre-Stop-1 network use; step 2 runs strictly offline. Step 4 (primary-source
  reads), step 7 (breakage-reviewer URL re-reads of new/changed citations), step 8
  (`just check-links-online`, if authorised), step 9/10 (`cargo` crate fetch and, if
  authorised, push on the spike branch), steps 11 and 12 (exact-ref `git fetch` of
  `quint-spec` before free-number checks), and step 13 (exact-ref `git fetch` /
  `git ls-remote`) each use the network only where authorised; `just check` stays strictly
  offline.
- **lychee, markdownlint, shell-fences and typos over `tickets/`.** Ticket prose writes
  repository paths and URLs as code spans, never Markdown links; the `shell-fences` prek
  hook skips `done` tickets, so step 13 runs and quotes it while T69 is still `todo`
  before setting `status: done`.

## Goal

`docs/explanation/prior-art.md` holds a new primary-source section surveying distributed
tracing specifications and the confirmed queues and brokers (split rows for AMQP
0-9-1/1.0, SQS/SNS and Redis Streams/BullMQ; where context travels, who creates spans,
pre-defined categories `(a)`–`(f)` for queue and broker rows only, dated arrival/default-on
evidence for Question 3, whole-page URLs per claim and dates read or "not verified", plus
reconciled introduction and limits). A new inward-only handbook page
`docs/explanation/distributed-tracing.md` is registered in `docs/manifest.yml` and
reachable from `docs/README.md`, synthesises Question 1's best practices for pachinko,
sets out Options A to D (plus any option found by research, labelled as found), names the
executor's recommendation (labelled as such, never as a ruling), and answers Questions 4
to 7 under Stop 1's attachment point with worked cases, a mixed-context batch example,
service-only vs library-trait comparison, and the complete wire/validation/limits/sampling/
baggage checklist. A throwaway prototype on `spike/t69-trace-propagation` (cut from Stop
2's `<fork sha>`, pushed only if Stop 3 authorises pushing it, never merged, with no
effect trait or telemetry call in `libpachinko`) is committed clean first and proves real
HTTP + owner-task propagation with independently scoped publisher and consumer clients,
programmatic assertions on trace IDs, parent IDs and links, a supersede case with distinct
publish origins or a redelivery case with one unchanged origin and two linked processing
spans, and a no-context control, with its reproducible command and output recorded in the
hand-back headed by `<tested spike sha>`. The maintainer has been given the research, the
recommendation page and the spike output, has ruled on the options, and the ruling is
quoted and dated in the hand-back (with conditional decision `0033` written only if asked
at Stop 4 and follow-up tickets `T70`/`T71` committed only after Stop 5 approval). On the
ticket branch, neither the net diff nor any non-merge commit in
`origin/quint-spec..HEAD` touches `docs/specs/`, `crates/`, `quint/`, `double/`,
`Cargo.toml` or `Cargo.lock`, and every merge in that range matches its
`origin/quint-spec` parent on those paths.

## Non-goals

- No change under `crates/`, `docs/specs/`, `quint/` or `double/` on the ticket branch, in
  the net diff or in any non-merge commit on `origin/quint-spec..HEAD`, and every merge in
  that range matches its `origin/quint-spec` parent on those paths.
- No change to `Cargo.toml` or `Cargo.lock` on the ticket branch, and no dependency added
  on the ticket branch (spike dependencies live solely on `spike/t69-trace-propagation`,
  which is never merged).
- No effect trait and no telemetry call in `libpachinko` on the spike branch (at most pure
  opaque context data if explicitly authorised at Stop 3).
- No change to `docs/reference/http-api.md`, `docs/reference/testing.md`,
  `docs/project/terminology.md` or `docs/reference/documentation-contract.md`.
- No collector, Docker container, shared `~/.cargo/registry` write or other write outside
  the worktree without explicit maintainer authorisation.
- No ruling by this ticket, and no option, attachment point or shed-retention policy
  treated as chosen before the maintainer rules.
- No decision record `0033` unless the maintainer's Stop 4 ruling explicitly asks for a
  record now rather than in a follow-up (and `0033` is confirmed free on the freshly
  fetched `origin/quint-spec`).
- No follow-up ticket file (`T70`, `T71`) committed before Stop 5 approves its drafted text
  (and each number is confirmed free on the freshly fetched `origin/quint-spec`).
- No re-opening of persistence, authentication or TLS (`docs/project/purpose-and-scope.md`),
  one queue per deployment, decision `0023`, decision `0025`, decision `0026`, decision
  `0027`, T39's read-only shed listing or `NeverRefusedForCapacity`.
- Nothing installed and nothing run from any queue or broker surveyed in step 4.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/explanation/prior-art.md` | shared, own lines | The new distributed-tracing survey section; reconciled introduction dates and methods, "How to read the evidence" and "What this page does not establish"; a line under "Related pages" linking `docs/explanation/distributed-tracing.md` and any newly cited handbook page |
| `docs/explanation/distributed-tracing.md` | new | Best-practice synthesis (Question 1), attachment-point and shed-retention analysis, Options A to D (plus any found option), the executor's recommendation (labelled as such), and the full analysis of Questions 4 to 7 mapped onto `pachinko.allium`; inward links only, citing primary sources through `docs/explanation/prior-art.md` |
| `docs/manifest.yml` | shared, own lines | Registration entry for `explanation/distributed-tracing.md` (`canonical_for: ["distributed_tracing"]`); conditional entry for `decisions/0033-<slug>.md` only if Stop 4 asks for decision `0033` now |
| `docs/README.md` | shared, own lines | Link to `explanation/distributed-tracing.md` under Understand |
| `tickets/README.md` | shared, own lines | T69's Index row and Status cell; conditional rows, dependency-graph text and edges for `T70` and `T71` committed only after Stop 5 approves their drafted text (as T53 did for T60) |
| `tickets/T69-distributed-tracing-research.md` | ticket | `status:` and hand-back notes |
| `docs/decisions/0033-<slug>.md` | new, only if Stop 4 asks for it | Decision `0033` recording the Stop 4 ruling now rather than in a follow-up (slug chosen from the ruling; number checked free on freshly fetched `origin/quint-spec` first) |
| `docs/decisions/README.md` | shared, own lines, only if Stop 4 asks for decision `0033` | Table row and numbering sentence for decision `0033` |
| `tickets/T70-<slug>.md` | new, committed only after Stop 5 approves its text | First follow-up ticket drafted from the ruling (slug chosen from the ruling; number checked free on freshly fetched `origin/quint-spec` first) |
| `tickets/T71-<slug>.md` | new, committed only after Stop 5 approves its text | Second follow-up ticket drafted from the ruling, if the work splits into two (slug chosen from the ruling; number checked free on freshly fetched `origin/quint-spec` first) |

The throwaway spike on `spike/t69-trace-propagation` is outside this table: it runs in its
own worktree with its own `target/`, is cut from the Stop 2 ticket head (`<fork sha>`), is
pushed only if Stop 3 authorises pushing it (otherwise it stays local in the builder's
clone), and is **never merged** into `ticket/t69-distributed-tracing-research` or
`origin/quint-spec`. `docs/reference/documentation-contract.md` is untouched because
`docs/explanation/distributed-tracing.md` links inward only. Reserved numbers are decision
`0033` and follow-up tickets `T70` and `T71` only; other numbers are taken by sibling
tickets (`T60` holds decision `0030`), and any collision found on the freshly fetched base
is reported rather than renumbered.

## Steps

The spike (steps 9 and 10) is ordered **before** the ruling Stop (step 11) so that a
concrete, asserted trace — showing `traceparent` propagation through HTTP and the tokio
owner task across publish, pull and ack, plus a span link on supersede or redelivery and a
no-context control — informs the maintainer's ruling on Options A to D and on service-side
spans.

Running **two** Codex Sol (`codex exec -m gpt-6.2-sol`) reviews — checkpoint `T69-1` at
step 7 and checkpoint `T69-2` at step 13 — is the **maintainer's choice** and explicitly
departs from `CONVENTIONS.md` §14's default rule of reviewing "before each authorisation
stop". Aside from that checkpoint cadence, each review follows `CONVENTIONS.md` §14 as
printed (no model or harness delta). Add no further checkpoints by default; if the
maintainer approves the optional spike review offered at Stop 3, step 10 runs it after the
spike tests pass at the clean `<tested spike sha>` and before Stop 4 as checkpoint
`T69-1b`, recording its verdicts in `ai_tmp/review/T69-1b/verdicts.md` and in the
hand-back.

1. **The worktree and the baseline.** Work in the existing worktree on
   `ticket/t69-distributed-tracing-research`, whose maintainer-chosen base (2026-12-10) is
   `origin/quint-spec` at `6778e9b`. Run `just initialize` (network, authorised by this
   step — the **only** pre-Stop-1 network use) and confirm a green baseline `just check`
   on the untouched base (the manager's baseline at `6778e9b` ended
   `All checks passed and the worktree is unchanged.`). Quote the baseline line headed by
   its commit. The baseline **must be green to proceed**; a red baseline stops work and is
   reported. If `origin/quint-spec` lacks any item "What exists today" names (beyond
   deliberate moves from newly merged tickets such as `T48`, `T51`, `T52` or `T60`), stop
   and ask the maintainer which base to use.
2. **The re-read (strictly offline).** Use the `plan-change` skill. Do **not** fetch
   anything in this step. Re-read every item under "What exists today" and "The tickets a
   change would touch" against `origin/quint-spec`, recording each as confirmed or
   corrected (noting whether `T48`, `T51`, `T52` or `T60` have merged since this ticket
   was drafted). Establish the unverified header-handling item offline: read pinned `axum`
   0.8.9 / `hyper` 1.12.0 source **only from the local cargo registry, offline**. If a
   scratch probe against `target/debug/pachinko` (under `ai_tmp/`, uncommitted) is run,
   build with `just build` after step 1's warm `just initialize` (note that
   `pachinko serve` takes no `--offline` flag); if building would need to download anything,
   stop, record it, and defer the probe to after Stop 1 under an authorisation named there.
   Quote what was read or observed in the hand-back; commit nothing from this step.
3. **Authorisation required (Stop 1): scope of reading, systems, attachment point and shed
   retention.** Commit any step 2 hand-back update if needed and push
   `ticket/t69-distributed-tracing-research` (standing push authority, 2026-12-10, no
   force-push). Before any external research starts, put these questions to the maintainer
   with a recommended answer for each:
   - **Attachment point:** the request says "stored with the pocket", whereas in
     `docs/specs/pachinko.allium`, `Supersede`, `DeferBehindHeldVersion`,
     `DropStalePublish`, `RequeueUnsettledRecord`, `SupersedeUnsettledHeldVersion`,
     `ConsumeAcked*` and `DeadLetterNacked*` act on records and on versions of a record
     (and a held record with a deferred version carries two versions at once). Ask whether
     the research and Options B/C/D should evaluate context attached to a **pocket**, a
     **record slot**, **one version of a record**, or compare all three (recommending
     comparing all three with per-version as the primary candidate).
   - **Shed retention (`SupersededRecord` and `DeadLetter`):** should `SupersededRecord`
     and `DeadLetter` carry trace context (or drop it on shed), given `T39`'s 2026-11-24
     ruling ("An operator lists both shed queues, read-only. There is no replay and no
     consuming.", `tickets/T39-decide-q2-q6.md`, `status: deferred`)?
   - **Standards and specifications to read:** confirm W3C Trace Context
     (`traceparent`/`tracestate`), W3C Baggage, the W3C Trace Context AMQP draft, the W3C
     Trace Context MQTT draft, OpenTelemetry messaging semantic conventions (plus SDK
     span-link limits), and CloudEvents' distributed-tracing extension, or add/drop any.
   - **Queues and brokers to survey:** confirm the split inventory — Apache Kafka,
     RabbitMQ (AMQP 0-9-1), RabbitMQ (AMQP 1.0), NATS JetStream, AWS SQS, AWS SNS, Google
     Cloud Pub/Sub, Azure Service Bus, Redis Streams, BullMQ, Celery, Sidekiq, Temporal,
     River and Oban — or add/drop any (and whether paid/Pro editions are in scope where
     relevant).
   - **Mapping of Question 4 on nack:** point out that in `pachinko.allium`, a nacked
     version becomes a `DeadLetter` (`DeadLetterNacked*`) and is not redelivered, whereas
     redelivery of the same version occurs on release or lapse (`RequeueUnsettledRecord`)
     and a deferred newer version is queued separately (`*VersionQueueDeferred`); confirm
     that Question 4 covers supersede, deferral, release/lapse redelivery, dead-lettering
     and lease-read recovery.
   - **Service-side spans (Question 6):** confirm comparing service-only instrumentation
     in `crates/pachinko` driven by `libpachinko`'s pure outcomes against a new
     `libpachinko` effect trait (requiring a decision record under decision `0003` and a
     ban plus proving fixture line under decision `0008`), beside Option C (no service
     spans).
   - **Inward-only links on `docs/explanation/distributed-tracing.md`:** confirm citing
     all external sources through `docs/explanation/prior-art.md`, leaving
     `docs/reference/documentation-contract.md` unchanged.

   Stop until the maintainer answers. Quote the answers in the hand-back, dated.
4. **The sources. Network, authorised by this step**, read-only, sending nothing about
   this repository. For each standard and each queue or broker confirmed at step 3, find
   primary sources (specification, draft, official documentation, official
   changelog/release notes or official source repository — allowing **one primary source
   per claim**, for injection, transit/storage, extraction, span emission and arrival date
   for the named version or official client) and answer the questions below from direct
   primary-page text alone. A claim seen only through a tool's summary stays "not
   verified". Record in the hand-back the exact URL fetched, the date read and the quoted
   sentence or table row each answer rests on. Raw fetches and notes stay in `ai_tmp/` and
   are never committed.

   **Pre-defined tracing categories for Question 3 (defined before research; applied to
   queue and broker rows only, never to standards):**

   - **(a)** carrier only: a generic carrier exists (headers, attributes or metadata map),
     with no official span emission of any kind (mutually exclusive with `(b)`, `(c)`,
     `(d)` and `(f)`; may appear alongside `(e)` when an external contrib/community
     integration adds OpenTelemetry spans on top of that carrier);
   - **(b)** official client instrumentation emitting OpenTelemetry spans or using the
     OpenTelemetry API, opt-in;
   - **(c)** official client instrumentation emitting OpenTelemetry spans or using the
     OpenTelemetry API, on by default;
   - **(d)** the broker or server itself emits OpenTelemetry spans or uses the
     OpenTelemetry API;
   - **(e)** a separate contrib or community OpenTelemetry integration;
   - **(f)** native or vendor tracing that is not OpenTelemetry (for example a vendor's
     own tracer), counted apart.

   A queue or broker row may combine non-conflicting categories (for example `(a) + (e)`,
   `(b) + (d)`, `(d) + (e)` or `(b) + (f)`), never `(a)` with `(b)`, `(c)`, `(d)` or
   `(f)`; list every verified category, or record `not verified` where primary sources are
   silent or unreachable.

   | Standard or system | Questions to answer from primary sources |
   | --- | --- |
   | W3C Trace Context | Specification status/version; wire format, field widths and character rules for `traceparent` and `tracestate`; `tracestate` size/entry limits; validation and handling of malformed or untrusted headers; `trace-flags` sampling rules and mutation rules |
   | W3C Baggage | Specification status/version; header format; size, byte and member limits; propagation and security/privacy guidance for untrusted callers and intermediaries |
   | W3C Trace Context AMQP | Maturity/status of the draft as read; where `traceparent` and `tracestate` travel in AMQP properties/headers; any intermediary or batch guidance |
   | W3C Trace Context MQTT | Maturity/status of the draft as read; where `traceparent` and `tracestate` travel in MQTT user properties; any intermediary or batch guidance |
   | OpenTelemetry messaging semantic conventions | Stability status as read; span kinds (`PRODUCER`, `CONSUMER`, `CLIENT`, `SERVER`, `INTERNAL`); the `create`, `publish` (or `send`), `receive`, `process` and `settle` operations; parent-child vs span links (single, batch publish, batch pull/receive, async processing, retries/redeliveries); required and recommended attributes; broker/intermediary guidance; OpenTelemetry specification or SDK span-link count limits (lead to verify) |
   | CloudEvents distributed-tracing extension | Status/maturity as read; extension attributes (`traceparent`, `tracestate`); HTTP binary vs structured content mode mapping; intermediary guidance |
   | Apache Kafka | Where trace context travels (injection, transit, extraction); whether the broker or official clients create spans; category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default; batch/compaction/retry notes if documented |
   | RabbitMQ (AMQP 0-9-1) | Where context travels (injection, transit, extraction); whether the broker or official AMQP 0-9-1 clients create spans; category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | RabbitMQ (AMQP 1.0) | Where context travels (injection, transit, extraction in AMQP 1.0); whether the broker or official AMQP 1.0 clients create spans; category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | NATS JetStream | Where context travels (injection, transit, extraction); whether the server or official clients create spans (including any server-side tracing feature); category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | AWS SQS | Where context travels (`MessageAttributes`, `MessageSystemAttributes` / `AWSTraceHeader`, W3C vs X-Ray); whether the service or official AWS SDKs create spans; category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | AWS SNS | Where context travels (`MessageAttributes`, `AWSTraceHeader`, fan-out propagation to SQS/HTTP); whether the service or official AWS SDKs create spans; category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | Google Cloud Pub/Sub | Where context travels (injection, transit, extraction); whether the service or official client libraries create spans; category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | Azure Service Bus | Where context travels (`ApplicationProperties`, `Diagnostic-Id`, `traceparent`); whether the service or official Azure SDKs create spans; category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | Redis Streams | Where context travels (stream entry fields); whether Redis server or official Redis clients create spans; category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | BullMQ | Where context travels (job options/metadata/payload); whether BullMQ creates spans (including any telemetry interface/hook); category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | Celery | Where context travels (injection, transit, extraction); whether Celery core creates spans; category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | Sidekiq | Where context travels (injection, transit, extraction); whether Sidekiq core creates spans; category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | Temporal | Where context travels (`Header` payloads / context propagators); whether Temporal Server or official SDKs create spans; category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | River | Where context travels (job metadata JSON / middleware); whether River creates spans (free vs Pro if documented); category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |
   | Oban | Where context travels (job `meta` map); whether Oban emits Telemetry or OpenTelemetry spans (free vs Pro if documented); category `(a)`–`(f)`; when built-in or official tracing support arrived (release and date, from own changelog/release notes) and whether on by default |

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
   - a table of the confirmed standards and specifications from step 4 (using the exact
     confirmed names in column 1; standards are **not** classified `(a)`–`(f)`), with
     status/maturity as read, key rules bearing on pachinko, whole-page link(s) (never to
     a heading, per `docs/reference/documentation-contract.md`), date read and evidence
     grade — or `not verified` (a `not verified` row still keeps its exact column-1 name);
   - a table of the confirmed queues and brokers from step 4 (using the exact confirmed
     split names in column 1: `RabbitMQ (AMQP 0-9-1)` apart from `RabbitMQ (AMQP 1.0)`,
     `AWS SQS` apart from `AWS SNS`, `Redis Streams` apart from `BullMQ`): one row per
     system giving where context travels, who creates spans, category `(a)`–`(f)`,
     release/date of arrival and whether on by default, whole-page primary-source link(s)
     per claim, date read and evidence grade — or `not verified`;
   - a structured synthesis answering Question 3 ("Is OpenTelemetry first-class?"): state
     the exact cohort (queue and broker rows only), count per category `(a)`–`(f)`,
     denominator, and unknowns / "not verified"; state any trend **only** from dated
     changelog/release-note changes read at step 4, labelling single-date observations
     strictly as "observed on `<date>`";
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
   (zero URI-scheme links and zero bare `http:`, `https:` or `mailto:` text), citing every
   external specification and queue/broker through `docs/explanation/prior-art.md`. Every
   design section follows Stop 1's confirmed attachment point(s). It covers:
   - **Current state:** `tracing` + `tracing-subscriber` (`fmt` to stderr, no OTel), opaque
     payloads, no headers/metadata on pockets or records, no trace header extracted
     (`BoundedJson` reads `Content-Length` and `axum`'s `Json` checks `Content-Type`), and
     T54's `#[serde(deny_unknown_fields)]` (`400 bad_request`, with `records[n]` paths on
     `BatchRow` fields only), linking `docs/reference/http-api.md`,
     `docs/explanation/architecture.md` and `docs/specs/pachinko.allium`;
   - **Question 1 best-practice synthesis (not just an inventory):** drawing on step 4's
     verified standards in `docs/explanation/prior-art.md`, state:
     - which guidance applies to pachinko given each source's status or maturity as read;
     - who emits each span (publishing service, pachinko service, consuming service);
     - where the **origin (creation) context** travels, explicitly separated from the
       **per-hop HTTP transport context** on publish, pull, lease read and settle;
   - **Attachment point and shed-retention analysis (per Stop 1):** evaluate whichever
     attachment point(s) Stop 1 confirmed (pocket, record slot, one version of a record,
     or a comparison of all three) across `pachinko.allium`'s rules, and analyse shed
     retention on `SupersededRecord` and `DeadLetter` carrying forward `T39`'s 2026-11-24
     ruling ("An operator lists both shed queues, read-only. There is no replay and no
     consuming.");
   - **Options:** at least these four, plus any fifth option step 4 found (explicitly
     labelled as found by research), each with upsides, downsides and repo impact:
     - **(A) None:** callers place trace context inside the opaque base64 `payload` bytes
       (because T54 rejects unknown JSON fields);
     - **(B) Opaque metadata map:** a bounded, opaque key-value metadata map stored per
       Stop 1's attachment point and returned on pull (and lease read);
     - **(C) First-class trace-context field:** a structured trace-context field stored
       per Stop 1's attachment point and returned on pull (and lease read), without
       pachinko emitting its own spans;
     - **(D) Option C plus service-side spans:** Option C plus spans pachinko emits for
       publish, pull, ack, nack, release and lapse/tick with messaging attributes,
       explicitly comparing the two architectures under Question 6 below;
   - **Executor's recommendation:** name one recommended option, clearly labelled as the
     executor's recommendation and never as a ruling;
   - **Questions 4 to 7 for the recommended shape (following Stop 1's attachment point):**
     if Stop 1 approved only a single, coarser attachment point (one context per pocket),
     the worked cases and mixed-context batch below still run and explicitly show where
     per-record, per-version or per-row origin is lost as that option's limitation, rather
     than assuming a finer attachment point:
     - *Question 4 (supersede, deferral, redelivery, dead-lettering and recovery):*
       worked cases where **each case names three things separately** — (i) the
       publisher's **origin context**, (ii) the consumer's **processing attempt**, and
       (iii) the **HTTP or settle spans** — covering all six scenarios:
       1. version A held while newer version B is deferred (`DeferBehindHeldVersion`: the
          held view and any ack or nack of A never carry B's context under per-version
          attachment, or showing what is lost under a coarser attachment);
       2. the later delivery of B (after lease end via `SupersedeUnsettledHeldVersion`,
          `ConsumeAckedVersionQueueDeferred` or `DeadLetterNackedVersionQueueDeferred`);
       3. a stale arrival (`DropStalePublish`) and an equal-rank arrival (rejected; changes
          nothing);
       4. a winning publish that carries **no** trace context;
       5. release or lapse redelivery of the same unsettled version
          (`RequeueUnsettledRecord`) as a new processing attempt;
       6. consumer recovery through `GET /consumers/{consumer_id}/lease` after a lost pull
          reply — noting that recovery applies **only** to a pull that took effect while
          its lease is still active, whereas if the caller disconnected before the owner
          task handled the pull, the owner skipped it (`crates/pachinko/src/actor.rs`): the
          lease read answers `204` when that pull would have claimed a new lease, and `200`
          with the existing held set when the consumer already held an active lease;
     - *Question 5 (batch publish and batch pull):* a **mixed-context batch example**
       showing:
       - one `POST /records` request carrying **two ranks for one key in the same
         request**, plus an **`equal_rank` row** and a **row with no trace context**;
       - per-row origin context kept per returned record on
         `POST /consumers/{consumer_id}/pull` (or explicitly noting where per-row origin
         is lost if Stop 1 selected a coarser pocket-level attachment);
       - a **link-truncation policy**, given `--max-batch-rows` (`1,000`) and
         `--max-pull-batch` (`100`, configurable) against any verified OpenTelemetry
         specification or SDK span-link count limit from step 4;
     - *Question 6 (service-side spans and the effects boundary):* compare two
       architectures side by side — (1) **service-only instrumentation in
       `crates/pachinko` driven by `libpachinko`'s pure outcomes** (noting that `actor.rs`
       already logs from `TickReport`, while `PublishOutcome::Superseded` folds `Supersede`
       and `DeferBehindHeldVersion` into one variant so rule-level spans may need richer
       pure outcome data without adding an effect trait) vs (2) **a `libpachinko` effect
       trait** (requiring under decision `0003` a decision record first, a spec-named
       trait, a deterministic fake and a service adapter, and under decision `0008` a ban
       in `libpachinko` — either a `crates/libpachinko/clippy.toml` `disallowed-*` entry
       or a crate ban in `scripts/check-effects.sh` — plus a fixture line in
       `tests/fixtures/effects-violation/` proving the ban fires) — alongside crossing the
       tokio mpsc owner-task channel (`crates/pachinko/src/actor.rs`) and decision 0019's
       throughput sensitivity;
     - *Question 7 (wire format, validation, limits, sampling and baggage):* decide and
       compare all eight points:
       1. precedence when both an HTTP header and a stored JSON field are present;
       2. reserved keys in a metadata map (Option B);
       3. duplicate or missing fields / repeated headers;
       4. an HTTP-valid header carrying a W3C-invalid value, distinguished from an HTTP
          parser rejection;
       5. refusal order at transport against the domain (`docs/decisions/0025-caller-contract.md`);
       6. byte limits per stored version and per reply, and aggregate retained memory
          under `NeverRefusedForCapacity`;
       7. who samples, and whether a remote `sampled` flag drives local span export;
       8. what W3C Baggage (if any) may be stored, returned or exported.

   Run `just check-docs`.
7. **Adversarial review of the plan and research (`CONVENTIONS.md` §14, checkpoint
   T69-1).** Run both lenses (`conformance` and `breakage`) with `codex exec -m gpt-6.2-sol`
   over **this ticket's own text (`tickets/T69-distributed-tracing-research.md`, the
   approved plan)**, `docs/explanation/prior-art.md`,
   `docs/explanation/distributed-tracing.md`, `docs/manifest.yml`, `docs/README.md` and
   the hand-back's source list.
   - **Breakage lens (network authorised by this step for re-fetching new or changed
     citations only; never regrade older rows):** re-fetches every new or changed URL
     cited in `docs/explanation/prior-art.md` and reports any row whose claim the primary
     page does not support, any summary-only claim, any trend claim lacking dated
     evidence, any link to a heading, any outward link on
     `docs/explanation/distributed-tracing.md`, any unsourced claim, and any statement
     about `pachinko.allium` or `crates/` that disagrees with the tree. A new or changed
     row re-read and upheld may carry the `second reader` grade; earlier rows are never
     regraded. If no reviewer could reach the network, record that in the hand-back and
     keep every new row at `one reader`.
   - **Conformance lens:** checks this ticket's plan and both pages against Stop 1's
     confirmed scope, all seven questions (including Question 1 synthesis, Question 3
     categories `(a)`–`(f)` on queue/broker rows only, Question 4's six worked cases,
     Question 5's mixed batch, Question 6's two architectures, Question 7's eight points),
     Options A to D, borrowed-word hygiene, `docs/reference/documentation-contract.md`,
     and that no prose reads as a ruling.

   Triage and apply valid fixes per `CONVENTIONS.md` §14 (running a second round if any
   high finding is valid), rerun `just check-docs`, and record verdicts in
   `ai_tmp/review/T69-1/verdicts.md` and in the hand-back.
8. **Authorisation required (Stop 2): the outward links.** Commit the reviewed pages on
   `ticket/t69-distributed-tracing-research` and push (standing push authority,
   2026-12-10, no force-push); record this commit as `<fork sha>` for step 9.
   `docs/explanation/prior-art.md` adds `https://` links that offline `just check` does
   not resolve. Note explicitly in the Stop question that `just check-links-online` is
   **repo-wide**, and because `lychee.toml` sets `cache = true` and
   `accept = [200, 204, 206, 429]`, green output does not prove a fresh `200` read of
   every newly cited URL. Ask the maintainer whether to run `just check-links-online`
   (network), with a recommendation. If authorised, run it and quote its result headed by
   its commit; if not, record in the hand-back that it was not run.
9. **Authorisation required (Stop 3): the spike's scope.** Before creating the spike
   worktree, writing any spike code, fetching any crate, or pushing the spike branch, put
   this concrete spike contract to the maintainer with a recommended answer for each item:
   - **Fork commit and separate push authorisation:** cut `spike/t69-trace-propagation`
     from `<fork sha>` (the ticket branch head as already pushed at Stop 2), and ask for
     explicit authorisation to push `spike/t69-trace-propagation` to `origin` for
     inspection (never merged). If the maintainer declines pushing the spike branch, the
     spike stays local in the spike worktree / builder's clone and its evidence is the
     quoted test output headed by the local `<tested spike sha>` (recorded in the
     hand-back).
   - **Own worktree and `target/`:** run the spike in its own git worktree with its own
     `target/` directory so compiling the spike never dirties or invalidates the ticket
     branch's worktree or build directory.
   - **Path allowlist and `libpachinko` bound:** list every path the spike may edit. The
     spike adds **no effect trait and no telemetry call** in `libpachinko` (a new effect
     kind needs a decision record first, and `0033` can only follow Stop 4's ruling). The
     spike changes `crates/pachinko` (plus spike `Cargo.toml` / `Cargo.lock`), and **at
     most pure data** in `libpachinko` (an opaque context value carried through
     `Publication` and the views); if even that pure-data change in `libpachinko` is
     wanted, name its exact paths here.
   - **Dependency and feature bounds:** list the exact candidate crates, versions and
     features proposed on `spike/t69-trace-propagation` only, stating that compatibility
     with `rustc 1.99.1`, `tracing 0.1.44` and `axum 0.8.9` is a **hypothesis until the
     spike build passes**, and confirming zero dependency changes on the ticket branch.
   - **`CARGO_HOME` and writes outside the worktree:** a default `cargo` fetch writes to
     the shared `~/.cargo/registry` (`CARGO_HOME`), which is outside the worktree. Ask the
     maintainer to choose between: (i) setting `CARGO_HOME` to a gitignored or never-staged
     directory inside the spike worktree (for example `<spike-worktree>/.cargo-home`) so
     nothing writes outside the worktree **(Recommended)**, or (ii) explicitly approving
     writing to shared `~/.cargo/registry`. Explicitly state whether anything else outside
     the worktree (collector, Docker, external tool) is proposed (default: **none**;
     anything outside the worktree requires explicit approval here).
   - **What the spike proves (end-to-end propagation, not just spans):**
     - normal HTTP (`axum` router) and owner-task (`actor.rs`) path;
     - publisher and consumer as **independently scoped clients** (the consumer extracts
       context strictly from the pull reply, with no ambient or hardcoded trace/span IDs);
     - programmatic assertions on trace IDs, parent IDs and span links;
     - for a supersede case, **distinct publish origins** for the superseded and the
       winning version, the consumer linking only the winner's; or for a release or lapse
       redelivery case, **one unchanged publish origin** with two distinct processing
       spans both linked to it;
     - a **control case with no caller context**;
     - an in-memory or stdout exporter (recommending an in-memory exporter printed
       deterministically by the spike test).
   - **Named build and test commands (against the spike lockfile) and network fetch:**
     name the exact build and test commands to run on the spike branch, and ask for
     explicit network authorisation for `cargo` on the spike branch to fetch the approved
     crates from crates.io.
   - **Optional spike review (`T69-1b`):** note that `T69-2` covers
     `<fork sha>..<tested spike sha>` at close; ask only as an option whether the
     maintainer wants an extra Sol review (`T69-1b`) of the spike after its tests pass and
     before Stop 4 (default: no extra checkpoint).

   Stop until the maintainer answers. Quote the answers in the hand-back, dated.
10. **The spike (`spike/t69-trace-propagation`).** In a dedicated git worktree with its
    own `target/` (and `CARGO_HOME` set as approved at Stop 3), cut
    `spike/t69-trace-propagation` from `<fork sha>` (the Stop 2 ticket head). Implement
    strictly the Stop 3 allowlist and bounds:
    - zero effect traits and zero telemetry calls in `libpachinko` (at most the Stop 3
      approved pure opaque context data);
    - run through the normal HTTP and owner-task path with independently scoped publisher
      and consumer clients, extracting context from the pull reply with no ambient or
      hardcoded IDs;
    - assert trace IDs, parent IDs and span links across publish -> pull -> ack, a
      supersede case with distinct publish origins or a redelivery case with one origin
      and two linked processing spans, and a no-context control using the approved
      in-memory or stdout exporter;
    - do not gate the spike on `just check` and do not install or run anything outside the
      worktree unless Stop 3 explicitly authorised it;
    - **commit first, verify clean, then test:** commit the spike on
      `spike/t69-trace-propagation`, confirm `git status --short --untracked-files=all` is
      empty in the spike worktree, record that clean commit as `<tested spike sha>`, and
      **then** run the named build and test commands at `<tested spike sha>` against the
      spike lockfile;
    - if Stop 3 authorised pushing `spike/t69-trace-propagation`, push it to `origin`
      (never merge); if Stop 3 declined the push, leave it local in the spike worktree /
      builder's clone and record that answer in the hand-back;
    - if the maintainer approved the optional spike review at Stop 3, run checkpoint
      `T69-1b` (`CONVENTIONS.md` §14, `codex exec -m gpt-6.2-sol`) over
      `<fork sha>..<tested spike sha>` after the spike tests pass and before Stop 4,
      recording verdicts in `ai_tmp/review/T69-1b/verdicts.md` and in the hand-back.

    Return to `ticket/t69-distributed-tracing-research`. Record in this ticket's
    hand-back notes: `<fork sha>`, `<tested spike sha>`, whether the spike push was
    authorised or declined at Stop 3, the exact crates/features added on the spike branch,
    the lessons learned (owner-task channel crossing, `libpachinko` outcome/data seam
    friction, validation edge cases), and the **exact reproducible command and its full
    quoted output** headed by `<tested spike sha>`.
11. **Authorisation required (Stop 4): the maintainer's ruling on the options.** First run
    `git fetch origin '+refs/heads/quint-spec:refs/remotes/origin/quint-spec'` (network,
    authorised by this step; fail closed on any fetch error) and check on
    `origin/quint-spec` that `0033` is still free (`docs/decisions/0033-*.md`,
    `docs/manifest.yml`, `docs/decisions/README.md`); report any collision and never
    renumber. Commit the hand-back update on `ticket/t69-distributed-tracing-research` and
    push (standing push authority, 2026-12-10, no force-push). Present to the maintainer:
    - the prior-art summary, what could not be verified, and the Question 3 cohort/counts
      over queue and broker rows `(a)`–`(f)` (and any dated trend evidence);
    - Question 1's best-practice synthesis, Options A to D (and any fifth option found by
      research), with consequences for pachinko and the executor's labelled recommendation;
    - `<fork sha>`, `<tested spike sha>`, the reproducible command and quoted trace output,
      and practical lessons from the spike;
    - these questions, with a recommended answer for each and none assumed:
      1. which option (A, B, C, D, E or another — under D, service-only spans driven by
         pure outcomes vs a `libpachinko` effect trait; under E, variant E1 or E2);
      2. if B, C, D or E, the attachment point (one version of a record or the record slot,
         per Stop 1; pocket attachment was not studied) and shed retention on
         `SupersededRecord` and `DeadLetter` (with `T39`'s read-only listing);
      3. supersede, deferral, redelivery, dead-letter and lease-read recovery semantics
         (Question 4's six cases);
      4. batch publish and batch pull link representation and link-truncation policy
         (Question 5);
      5. wire format, precedence, reserved keys, duplicate/missing fields, W3C-invalid vs
         HTTP-invalid handling, refusal order (decision `0025`), byte/memory limits under
         `NeverRefusedForCapacity`, sampling and baggage policy (Question 7);
      6. whether to write decision `0033` (`docs/decisions/0033-<slug>.md`, plus its
         `docs/manifest.yml` and `docs/decisions/README.md` rows) now in T69 or leave it
         to the follow-up ticket(s);
      7. whether to draft follow-up ticket(s) under reserved ids `T70` (and `T71` if
         split), and how they order against `T48`, `T51`, `T52` and `T60`.

    Stop until the maintainer answers. Quote the ruling in the hand-back, dated. If the
    ruling asks for decision `0033` now (and `0033` was confirmed free on the freshly
    fetched `origin/quint-spec`), write `docs/decisions/0033-<slug>.md`, register it in
    `docs/manifest.yml` and `docs/decisions/README.md`, and run `just check-docs`. An
    answer naming an unresearched design is recorded and stopped on again.
12. **Authorisation required (Stop 5): approve drafted follow-up tickets before committing
    them.** First run
    `git fetch origin '+refs/heads/quint-spec:refs/remotes/origin/quint-spec'` (network,
    authorised by this step; fail closed on any fetch error). Under the Stop 4 ruling,
    write in the hand-back the re-read list of every file and layer a follow-up would
    change (`docs/specs/pachinko.allium`, `quint/pachinko.qnt`, `crates/libpachinko/`,
    `crates/pachinko/`, `double/`, `docs/reference/http-api.md`,
    `docs/reference/testing.md`, `docs/explanation/security-model.md`, and any decision
    record; empty with an explanation if Option A or deferred was chosen).
    - **If Stop 4 asked for follow-up tickets (`T70`, and `T71` if two):** check on the
      freshly fetched `origin/quint-spec` that `T70` (and `T71`) are still free
      (`tickets/T70-*.md`, `tickets/T71-*.md`, `tickets/README.md`); report any collision
      and never renumber. **Do NOT commit `T70`, `T71` or their `tickets/README.md` rows
      before Stop 5.** Draft their full text in the Stop 5 chat message or in `ai_tmp/`
      (never committed), commit only the hand-back/decision-0033 update on
      `ticket/t69-distributed-tracing-research` and push (standing push authority,
      2026-12-10, no force-push), and stop for the maintainer to approve the drafted text
      (scope, dependencies on `T48`/`T51`/`T52`/`T60`, and wording). **Only after** the
      maintainer approves the text at Stop 5, write and commit `tickets/T70-<slug>.md`
      (and `tickets/T71-<slug>.md` if two) and their rows, dependency-graph text and edges
      in `tickets/README.md`.
    - **If Stop 4 asked for no follow-up ticket files:** commit the hand-back impact list
      and push (standing push authority, 2026-12-10, no force-push), and confirm at Stop 5
      that no `T70`/`T71` files are to be written.

    Stop until the maintainer answers; quote the answer in the hand-back, dated.
13. **Close.**
    - Run `git fetch origin '+refs/heads/quint-spec:refs/remotes/origin/quint-spec'`
      (and `'+refs/heads/spike/t69-trace-propagation:refs/remotes/origin/spike/t69-trace-propagation'`
      unless Stop 3 declined pushing the spike branch) — network, authorised by this step;
      fail closed on any fetch error — and merge `origin/quint-spec` (`CONVENTIONS.md` §11:
      the remote-tracking branch as that fetch left it, never a local branch). If the merge
      changed `docs/explanation/prior-art.md`, `docs/manifest.yml`, `docs/README.md`,
      `tickets/README.md` or any item under "What exists today" / "The tickets a change
      would touch", reconcile the edited pages and note moved facts in the hand-back. If
      any edit after Stop 2 changed a checked URL in `docs/explanation/prior-art.md`,
      either ask for authorisation to rerun `just check-links-online` or explicitly label
      Stop 2's earlier result with the exact commit it covered.
    - Complete the hand-back notes (each quoted output headed by its commit) and confirm
      no scratch or probe file is tracked. **Leave `status: todo` for now.**
    - **Lint shell fences before setting `status: done`:** run
      `prek run shell-fences --files tickets/T69-distributed-tracing-research.md` (and any
      committed `T70`/`T71` and `tickets/README.md`, because `scripts/shell_fences.py`
      requires `prek`'s pinned `shellcheck` and skips `done` tickets) while T69 is still
      `todo`, and quote its passing output showing a nonzero count of fences checked for
      T69 in the hand-back.
    - Only after `prek run shell-fences` passes and is quoted, set `status: done` in
      `tickets/T69-distributed-tracing-research.md` and `tickets/README.md` and commit.
    - **Adversarial review** (`CONVENTIONS.md` §14, checkpoint `T69-2`): both lenses
      (`codex exec -m gpt-6.2-sol`) over the whole ticket diff against
      `origin/quint-spec` **and** the spike's diff (`<fork sha>..<tested spike sha>`),
      recording verdicts in `ai_tmp/review/T69-2/verdicts.md` and in the hand-back. Verify:
      no text treats a recommendation as a ruling before Stop 4; no claim about another
      system lacks its primary source or relies on a tool summary;
      `docs/explanation/distributed-tracing.md` carries zero URI-scheme links or bare
      `http:`/`https:`/`mailto:` text; neither the net diff nor any non-merge commit
      in `origin/quint-spec..HEAD` touched `docs/specs/`, `crates/`, `quint/`, `double/`,
      `Cargo.toml` or `Cargo.lock`, and every merge in that range matched its
      `origin/quint-spec` parent on those paths; the spike added no effect trait or
      telemetry call to `libpachinko`, was committed clean before testing, and proved
      end-to-end propagation;
      every commit in `<fork sha>..<tested spike sha>` is an ancestor of neither `HEAD`
      nor `origin/quint-spec` (and remote matches `<tested spike sha>` unless Stop 3
      declined pushing it); no reserved number other than `0033`, `T70` and `T71` was
      used; and `prek run shell-fences` ran while `status: todo`. Triage and apply valid
      fixes per §14 (second round if any high finding is valid). **If any closing-review
      fix edits a shell fence in T69 after `status: done` was set**, set `status:` back to
      `todo`, re-run `prek run shell-fences --files tickets/T69-distributed-tracing-research.md`
      quoting an output that shows a nonzero count of fences checked for T69, and then set
      `status: done` again.
    - Use the `project-check` skill, run the Verification commands below (including
      `just check`), and requote every Verification output at the resulting commit.
    - Push the final commit to `ticket/t69-distributed-tracing-research` (covered by the
      maintainer's 2026-12-10 standing push authority for this branch, with no force-push).
      **Authorisation required:** opening a pull request and merging are each separately
      asked for.

## Acceptance criteria

- The baseline line of `just check` on untouched `origin/quint-spec` (`6778e9b`) is green
  and quoted, headed by its commit.
- Every item under "What exists today" and "The tickets a change would touch" is recorded
  as confirmed or corrected, and the unverified header-handling item is established
  offline from the local cargo registry (or built with `just build` after step 1's warm
  `just initialize`; deferred after Stop 1 if any download would be needed). No external
  fetch occurred before Stop 1 except step 1's `just initialize`.
- The maintainer's Stop 1 answers (attachment point, shed retention on `SupersededRecord`
  and `DeadLetter`, standards, split queues/brokers list, Question 4 nack mapping,
  Question 6 comparison, inward-only links) are quoted and dated, and no external
  research fetch or handbook edit occurred before Stop 1.
- Every confirmed standard (6 rows, not classified `(a)`–`(f)`) and every confirmed queue
  or broker (15 split rows: `RabbitMQ (AMQP 0-9-1)` apart from `RabbitMQ (AMQP 1.0)`,
  `AWS SQS` apart from `AWS SNS`, `Redis Streams` apart from `BullMQ`) appears under its
  exact column-1 name in the new section of `docs/explanation/prior-art.md` (rows reading
  `not verified` still present). Queue and broker rows carry where context travels, who
  creates spans, category `(a)`–`(f)` (or `not verified`), release/date of arrival and
  default-on status, whole-page primary-source URL(s) per claim and date read; no claim
  rests on a secondary source, tool summary or recollection; Question 3's synthesis
  reports the queue/broker cohort, per-category counts `(a)`–`(f)`, denominator, unknowns,
  and only dated trend claims (otherwise "observed on `<date>`").
- `docs/explanation/prior-art.md`'s introduction, "How to read the evidence", "What this
  page does not establish" and "Related pages" are reconciled and true of the page as it
  now stands, without regrading older rows.
- `docs/explanation/distributed-tracing.md` exists, is registered in `docs/manifest.yml`
  with its own `canonical_for` topic, is linked from `docs/README.md`, carries zero
  URI-scheme links and zero bare `http:`, `https:` or `mailto:` text, includes Question
  1's best-practice synthesis, follows Stop 1's attachment point (showing where per-row or
  per-version origin is lost if a coarser pocket attachment was chosen), analyses shed
  retention with `T39`'s read-only ruling, sets out Options A to D (plus any found option
  labelled as found), names the executor's recommendation (labelled as a recommendation,
  never as a ruling), answers Question 4's six worked cases (including the active-lease
  caveat on lease-read recovery, each naming origin context, processing attempt and
  HTTP/settle spans separately), Question 5's mixed-context batch example and
  link-truncation policy, Question 6's service-only vs library-trait comparison (including
  decision `0003` and `0008` requirements), and Question 7's eight
  wire/validation/limits/sampling/baggage points, and keeps borrowed terms strictly for
  other systems.
- `just check-links-online` ran with Stop 2 authorisation (with `lychee.toml`'s `cache`
  and `429` caveats noted and commit-labelled if any URL changed later) and its output is
  quoted, or the hand-back records that it was not run.
- Stop 3 authorised `<fork sha>` (Stop 2's pushed head), the spike's path allowlist,
  dependency/feature bounds, separate worktree and `target/`, `CARGO_HOME` location
  (inside the spike worktree or approved shared registry), named build/test commands,
  network crate fetch, and either pushing `spike/t69-trace-propagation` or declining the
  push, with nothing else outside the worktree unless explicitly approved.
- The spike on `spike/t69-trace-propagation` was committed before testing (with
  `git status --short --untracked-files=all` empty in the spike worktree at
  `<tested spike sha>`), adds no effect trait and no telemetry call to `libpachinko` (at
  most Stop 3-approved pure context data), runs the normal HTTP and owner-task path with
  independently scoped publisher and consumer clients, asserts trace IDs, parent IDs and
  span links across publish -> pull -> ack, a supersede case with distinct publish origins
  or a redelivery case with one unchanged publish origin and two linked processing spans,
  and a no-context control via an in-memory or stdout exporter, and its reproducible
  command and output are quoted in the hand-back headed by `<tested spike sha>`. Every
  commit in `<fork sha>..<tested spike sha>` (non-empty) is an ancestor of neither ticket
  `HEAD` nor `origin/quint-spec`, and either `origin/spike/t69-trace-propagation` matches
  `<tested spike sha>` or the hand-back quotes Stop 3's answer declining the spike push.
- The maintainer's Stop 4 ruling is quoted and dated in the hand-back, and nothing before
  Stop 4 chose an option.
- Stops 4 and 5 each ran an exact-ref `git fetch` of `quint-spec` before checking number
  availability. Decision `0033` (with `docs/manifest.yml` and `docs/decisions/README.md`
  entries) exists only if Stop 4 asked for it now and `0033` was free; follow-up tickets
  `T70` and/or `T71` (with `tickets/README.md` rows, dependency-graph text and edges) were
  drafted in chat or `ai_tmp/` and committed **only after** Stop 5 approved their text and
  each number was free; no other decision or ticket number was used.
- `git diff --no-renames --name-only origin/quint-spec...HEAD` touches no path under
  `docs/specs/`, `crates/`, `quint/`, `double/`, `Cargo.toml` or `Cargo.lock`; no non-merge
  commit in `origin/quint-spec..HEAD` (enumerated with `git rev-list`, with no path
  limiting) touches one; every merge commit in that range has a parent from
  `origin/quint-spec` and matches such a parent on those paths, so upstream changes it
  imports are not counted as the ticket's; and no path outside Files touched for the
  branch taken appears in the diff.
- `prek run shell-fences --files tickets/T69-distributed-tracing-research.md` ran and passed
  while `status:` was still `todo` (quoting an output with a nonzero count of fences
  checked for T69, and re-run the same way if any `T69-2` fix edited a fence) before
  setting `status: done`.
- Both adversarial reviews (`T69-1` covering this ticket's plan plus both pages and new or
  changed citations; `T69-2` covering the whole ticket diff plus
  `<fork sha>..<tested spike sha>`, plus `T69-1b` if approved at Stop 3; `CONVENTIONS.md`
  §14, `gpt-6.2-sol`) ran, and every valid finding is fixed or handed back.
- The closing exact fetch and merge of `origin/quint-spec` ran, Verification exited `0`
  and was requoted at the resulting commit, `just check` ends with
  `All checks passed and the worktree is unchanged.`, and
  `git status --short --untracked-files=all` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"), and the
block ends with an aggregate exit code (`exit "$fail"`) that is non-zero if any check
failed. Verification uses POSIX `grep -E`, `grep -F` and `awk` (never `rg` and never
`\b`). The exact `git fetch` and `git ls-remote` lines run under step 13's network
authorisation; `just check` itself runs strictly offline. Under the 2026-12-15 scope cut
(plan delta recorded in the hand-back), checks for the withdrawn analysis page, manifest
and `docs/README.md` rows and decision `0033` are dropped, and the allowlist matches the
final five files (`docs/explanation/prior-art.md`, `tickets/README.md`, `T69`, `T70` and
`T71`).

```bash
set -o pipefail
fail=0
base=origin/quint-spec
# Values filled from the hand-back (updated for the 2026-12-15 scope cut):
# - fork_sha: Stop 2 ticket head from which spike/t69-trace-propagation was cut
# - tested_spike_sha: clean tested commit SHA of spike/t69-trace-propagation
# - spike_pushed: 'yes' if Stop 3 authorised pushing spike/t69-trace-propagation
# - followup_files: T70 (draft, held for T71) and T71 (review ticket)
fork_sha='b750c55'
tested_spike_sha='46b28f1a0420888a6dcb4c06c725b4b7120fc622'
spike_pushed=yes
followup_files=(
  'tickets/T70-trace-context-propagation.md'
  'tickets/T71-review-tracing-research.md'
)
# Confirmed Stop 1 inventory (exact column-1 cell names in the new prior-art section;
# standards are not classified (a)-(f); queue/broker rows carry (a)-(f) or 'not verified'):
expected_standards=(
  'W3C Trace Context'
  'W3C Baggage'
  'W3C Trace Context AMQP'
  'W3C Trace Context MQTT'
  'OpenTelemetry messaging semantic conventions'
  'CloudEvents distributed-tracing extension'
)
expected_systems=(
  'Apache Kafka'
  'RabbitMQ (AMQP 0-9-1)'
  'RabbitMQ (AMQP 1.0)'
  'NATS JetStream'
  'AWS SQS'
  'AWS SNS'
  'Google Cloud Pub/Sub'
  'Azure Service Bus'
  'Redis Streams'
  'BullMQ'
  'Celery'
  'Sidekiq'
  'Temporal'
  'River'
  'Oban'
)

just check-docs; rc=$?; echo "check-docs: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi

# Clean scratch files first so a stale file can never be read.
mkdir -p ai_tmp; mkdir_rc=$?; echo "mkdir ai_tmp: exit $mkdir_rc"
if [ "$mkdir_rc" -ne 0 ]; then fail=1; fi
rm -f \
  ai_tmp/t69-names.txt \
  ai_tmp/t69-prior-art-section.txt \
  ai_tmp/t69-protected-diff.txt \
  ai_tmp/t69-protected-commits.txt \
  ai_tmp/t69-range-commits.txt \
  ai_tmp/t69-allowed.txt \
  ai_tmp/t69-spike-commits.txt \
  ai_tmp/t69-just-check.txt
rm_rc=$?; echo "rm scratch: exit $rm_rc"
if [ "$rm_rc" -ne 0 ]; then fail=1; fi

# Step 13 authorised ref fetch: always fetch exact quint-spec ref and fail closed on error.
git fetch origin '+refs/heads/quint-spec:refs/remotes/origin/quint-spec'
fetch_base_rc=$?; echo "git fetch quint-spec: exit $fetch_base_rc"
if [ "$fetch_base_rc" -ne 0 ]; then fail=1; fi

# Fresh origin/quint-spec must be an ancestor of HEAD (merge-base exits 0).
git merge-base --is-ancestor "${base}^{commit}" HEAD
base_ancestor_rc=$?; echo "base-is-ancestor-of-HEAD: exit $base_ancestor_rc"
if [ "$base_ancestor_rc" -ne 0 ]; then fail=1; fi

# Positive control: read and print the unfiltered diff against base; assert non-empty and names T69.
git diff --no-renames --name-only "${base}...HEAD" >| ai_tmp/t69-names.txt
names_rc=$?; echo "git diff names: exit $names_rc"
if [ "$names_rc" -ne 0 ] || [ ! -s ai_tmp/t69-names.txt ]; then fail=1; fi
cat ai_tmp/t69-names.txt
grep -F -c 'tickets/T69-distributed-tracing-research.md' ai_tmp/t69-names.txt; rc=$?; echo "diff names T69: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi

# New prior-art section heading, scoped extraction, scoped Markdown https positive control,
# exact column-1 standard rows, and exact column-1 queue/broker rows with (a)-(f) or 'not verified'.
heading='## Evidence for distributed tracing across queues and brokers'
grep -F -x -c -- "$heading" docs/explanation/prior-art.md; rc=$?; echo "prior-art heading: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
grep -F -x -c 'docs/explanation/prior-art.md' ai_tmp/t69-names.txt; rc=$?; echo "diff names prior-art: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
awk -v header="$heading" '$0 == header { in_section = 1; next } /^## / { in_section = 0 } in_section { print }' \
  docs/explanation/prior-art.md >| ai_tmp/t69-prior-art-section.txt
section_rc=$?; echo "extract prior-art section: exit $section_rc"
if [ "$section_rc" -ne 0 ] || [ ! -s ai_tmp/t69-prior-art-section.txt ]; then fail=1; fi
# Positive control scoped to the new section alone: it carries Markdown outward https links.
grep -F -c '](https://' ai_tmp/t69-prior-art-section.txt; rc=$?; echo "new section https link control: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
for entry in "${expected_standards[@]}"; do
  awk -F'|' -v expected="$entry" 'function trim(s) { gsub(/^[[:space:]]+|[[:space:]]+$/, "", s); return s } { gsub(/\\\|/, "") } /^\|/ { if (trim($2) != expected) next; rows++; if (NF != 7) next; if (trim($3) != "" && trim($4) != "" && $5 ~ /\]\(https:\/\/[^)[:space:]]+\)/ && trim($6) != "") ok++ } END { printf "rows=%d ok=%d\n", rows + 0, ok + 0; exit ((rows == 1 && ok == 1) ? 0 : 1) }' \
    ai_tmp/t69-prior-art-section.txt
  entry_rc=$?; echo "standard [${entry}]: exit $entry_rc"
  if [ "$entry_rc" -ne 0 ]; then fail=1; fi
done
for entry in "${expected_systems[@]}"; do
  awk -F'|' -v expected="$entry" 'function trim(s) { gsub(/^[[:space:]]+|[[:space:]]+$/, "", s); return s } { gsub(/\\\|/, "") } /^\|/ { if (trim($2) != expected) next; rows++; if (NF != 9) next; cat = trim($5); if (cat !~ /^\([a-f]\)( \+ \([a-f]\))*$/ && tolower(cat) != "not verified") next; if (cat ~ /\(a\)/ && cat ~ /\([bcdf]\)/) next; if (trim($3) != "" && trim($4) != "" && trim($6) != "" && $7 ~ /\]\(https:\/\/[^)[:space:]]+\)/ && trim($8) != "") ok++ } END { printf "rows=%d ok=%d\n", rows + 0, ok + 0; exit ((rows == 1 && ok == 1) ? 0 : 1) }' \
    ai_tmp/t69-prior-art-section.txt
  entry_rc=$?; echo "system [${entry}]: exit $entry_rc"
  if [ "$entry_rc" -ne 0 ]; then fail=1; fi
done

# Withdrawn files from the 2026-12-15 scope cut stay absent from HEAD.
for withdrawn in docs/explanation/distributed-tracing.md docs/decisions/0033-distributed-tracing-context-propagation.md; do
  if test -e "$withdrawn"; then echo "withdrawn absent ${withdrawn}: exit 1"; fail=1; else echo "withdrawn absent ${withdrawn}: exit 0"; fi
done

# Protected-path checks: neither the net diff nor any non-merge commit
# in origin/quint-spec..HEAD touched a protected path (merges compared against their quint-spec parent).
git diff --no-renames --name-only "${base}...HEAD" -- docs/specs crates quint double Cargo.toml Cargo.lock >| ai_tmp/t69-protected-diff.txt
protected_diff_rc=$?; echo "protected net diff: exit $protected_diff_rc"
if [ "$protected_diff_rc" -eq 0 ] && [ ! -s ai_tmp/t69-protected-diff.txt ]; then echo "protected net empty: exit 0"; else echo "protected net empty: exit 1"; fail=1; fi
protected_paths=(docs/specs crates quint double Cargo.toml Cargo.lock)
protected_hits=0
protected_report() {
  protected_hits=$((protected_hits + 1))
  printf '%s\n' "$1"
  printf '%s\n' "$1" >> ai_tmp/t69-protected-commits.txt || echo "protected report write failed"
}
: >| ai_tmp/t69-protected-commits.txt; report_rc=$?; echo "protected report reset: exit $report_rc"
if [ "$report_rc" -ne 0 ]; then fail=1; fi
git rev-list "${base}..HEAD" >| ai_tmp/t69-range-commits.txt
range_rc=$?; echo "protected rev-list (no path limiting): exit $range_rc"
if [ "$range_rc" -ne 0 ] || [ ! -s ai_tmp/t69-range-commits.txt ]; then fail=1; fi
while IFS= read -r c; do
  parent_line=$(git rev-list --parents -n 1 "$c")
  parent_rc=$?
  if [ "$parent_rc" -ne 0 ]; then protected_report "${c} parents: exit ${parent_rc}"; continue; fi
  read -r -a parents <<< "$parent_line"
  if [ "${#parents[@]}" -eq 2 ]; then
    touched=$(git diff-tree -r --name-only --no-commit-id "$c" -- "${protected_paths[@]}")
    touched_rc=$?
    if [ "$touched_rc" -ne 0 ]; then protected_report "${c} diff-tree: exit ${touched_rc}"
    elif [ -n "$touched" ]; then protected_report "${c}: ${touched}"; fi
  else
    matched=no; upstream=no
    for p in "${parents[@]:1}"; do
      git merge-base --is-ancestor "$p" "${base}^{commit}"; ancestor_rc=$?
      if [ "$ancestor_rc" -eq 0 ]; then
        upstream=yes
        git diff --quiet "$p" "$c" -- "${protected_paths[@]}"; diff_rc=$?
        if [ "$diff_rc" -eq 0 ]; then matched=yes; elif [ "$diff_rc" -ne 1 ]; then protected_report "${c} diff vs ${p}: exit ${diff_rc}"; fi
      elif [ "$ancestor_rc" -ne 1 ]; then protected_report "${c} merge-base vs ${p}: exit ${ancestor_rc}"; fi
    done
    if [ "$upstream" = no ]; then protected_report "${c}: merge has no parent from ${base}"
    elif [ "$matched" = no ]; then protected_report "${c}: merge differs from every ${base} parent on protected paths"; fi
  fi
done < ai_tmp/t69-range-commits.txt
echo "protected findings: ${protected_hits}"
if [ "$range_rc" -eq 0 ] && [ "$protected_hits" -eq 0 ]; then echo "protected commits empty: exit 0"; else echo "protected commits empty: exit 1"; fail=1; fi

# Follow-up tickets exist and are structurally registered, and every changed path is in the five-file allowlist.
{
  printf '%s\n' \
    'docs/explanation/prior-art.md' \
    'tickets/README.md' \
    'tickets/T69-distributed-tracing-research.md'
  for followup_file in "${followup_files[@]}"; do
    printf '%s\n' "$followup_file"
  done
} >| ai_tmp/t69-allowed.txt
allowed_rc=$?; echo "write allowed list: exit $allowed_rc"
if [ "$allowed_rc" -ne 0 ] || [ ! -s ai_tmp/t69-allowed.txt ]; then fail=1; fi
for followup_file in "${followup_files[@]}"; do
  case "$followup_file" in tickets/T70-*/*|tickets/T71-*/*) echo "${followup_file} path pattern: exit 1"; fail=1 ;; tickets/T70-[a-z0-9]*.md|tickets/T71-[a-z0-9]*.md) echo "${followup_file} path pattern: exit 0" ;; *) echo "${followup_file} path pattern: exit 1"; fail=1 ;; esac
  grep -F -x -c -- "$followup_file" ai_tmp/t69-names.txt; rc=$?; echo "${followup_file} in diff: exit $rc"
  if [ "$rc" -ne 0 ]; then fail=1; fi
  if test -f "$followup_file"; then echo "${followup_file} exists: exit 0"; else echo "${followup_file} exists: exit 1"; fail=1; fi
  followup_base=${followup_file##*/}
  followup_id=${followup_base%%-*}
  awk -F'|' -v id="$followup_id" -v file="$followup_base" 'function trim(s) { gsub(/^[[:space:]]+|[[:space:]]+$/, "", s); return s } /^\|/ && NF >= 4 { if (trim($2) == id && trim($4) == "`" file "`") count++ } END { print count + 0; exit (count == 1 ? 0 : 1) }' \
    tickets/README.md
  rc=$?; echo "${followup_id} README row: exit $rc"
  if [ "$rc" -ne 0 ]; then fail=1; fi
done
if [ "$names_rc" -eq 0 ] && [ -s ai_tmp/t69-names.txt ] && [ "$allowed_rc" -eq 0 ] && [ -s ai_tmp/t69-allowed.txt ]; then
  extra=$(grep -n -F -x -v -f ai_tmp/t69-allowed.txt ai_tmp/t69-names.txt)
  extra_rc=$?
  printf '%s\n' "$extra"
  if [ "$extra_rc" -eq 1 ] && [ -z "$extra" ]; then echo "allowed-paths: exit 0"; else echo "allowed-paths: exit 1 (rc=$extra_rc)"; fail=1; fi
else
  echo "allowed-paths: exit 1 (missing diff or allowlist)"
  fail=1
fi

# Spike branch check: if spike_pushed=yes, fetch spike ref explicitly and match ls-remote against
# tested_spike_sha; if spike_pushed=no (declined at Stop 3), skip remote checks and state so.
# In both cases, every commit in fork_sha..tested_spike_sha (non-empty) must be an ancestor of
# neither ticket HEAD nor origin/quint-spec (merge-base exits 1 for every commit; 0 or >=2 fails).
# The spike ref is fetched before any spike object is resolved, so a single-branch clone has it.
fetch_spike_rc=0
if [ "$spike_pushed" = yes ]; then
  git fetch origin '+refs/heads/spike/t69-trace-propagation:refs/remotes/origin/spike/t69-trace-propagation'
  fetch_spike_rc=$?; echo "git fetch spike ref: exit $fetch_spike_rc"
fi
# A shallow boundary hides ancestors, so merge-base would answer 1 for a real one: require full history.
shallow=$(git rev-parse --is-shallow-repository)
shallow_rc=$?; echo "shallow repository: '${shallow}' (exit $shallow_rc, want false)"
if [ "$shallow_rc" -ne 0 ] || [ "$shallow" != false ]; then fail=1; fi
fork_full=$(git rev-parse --verify "${fork_sha}^{commit}")
fork_rc=$?
tested_full=$(git rev-parse --verify "${tested_spike_sha}^{commit}")
tested_rc=$?
printf 'fork_sha=%s (exit %s) tested_spike_sha=%s (exit %s)\n' "$fork_full" "$fork_rc" "$tested_full" "$tested_rc"
if [ "$fork_rc" -ne 0 ] || [ -z "$fork_full" ] || [ "$tested_rc" -ne 0 ] || [ -z "$tested_full" ]; then fail=1; fi
if [ "$fork_rc" -eq 0 ] && [ "$tested_rc" -eq 0 ]; then
  git merge-base --is-ancestor "$fork_full" "$tested_full"; fork_tested_rc=$?
  if [ "$fork_tested_rc" -eq 0 ]; then echo "fork is ancestor of tested spike: exit 0"; else echo "fork is ancestor of tested spike: exit 1 (rc=$fork_tested_rc)"; fail=1; fi
  git merge-base --is-ancestor "$fork_full" HEAD; fork_head_rc=$?
  if [ "$fork_head_rc" -eq 0 ]; then echo "fork is ancestor of ticket HEAD: exit 0"; else echo "fork is ancestor of ticket HEAD: exit 1 (rc=$fork_head_rc)"; fail=1; fi
fi
if [ "$spike_pushed" = yes ]; then
  remote_line=$(git ls-remote --exit-code origin refs/heads/spike/t69-trace-propagation)
  remote_rc=$?
  remote_sha=${remote_line%%[[:space:]]*}
  printf 'ls-remote spike: sha=%s (exit %s)\n' "$remote_sha" "$remote_rc"
  spike_ref='refs/remotes/origin/spike/t69-trace-propagation'
  spike_sha=$(git rev-parse --verify "${spike_ref}^{commit}")
  spike_rc=$?
  printf 'fetched spike: sha=%s (exit %s)\n' "$spike_sha" "$spike_rc"
  if [ "$fetch_spike_rc" -eq 0 ] && [ "$remote_rc" -eq 0 ] && [ "$spike_rc" -eq 0 ] && [ "$tested_rc" -eq 0 ] && [ -n "$remote_sha" ] && [ "$remote_sha" = "$spike_sha" ] && [ "$remote_sha" = "$tested_full" ]; then
    echo "spike remote sha match: exit 0"
  else
    echo "spike remote sha match: exit 1"
    fail=1
  fi
elif [ "$spike_pushed" = no ]; then
  echo "spike remote checks skipped: spike_pushed=no (the Stop 3 decline must be quoted in the hand-back; not checked here)"
else
  echo "spike_pushed must be yes or no: exit 1"
  fail=1
fi
if [ "$fork_rc" -eq 0 ] && [ "$tested_rc" -eq 0 ] && [ -n "$fork_full" ] && [ -n "$tested_full" ]; then
  git rev-list "${fork_full}..${tested_full}" >| ai_tmp/t69-spike-commits.txt
  rev_list_rc=$?; echo "spike rev-list: exit $rev_list_rc"
  if [ "$rev_list_rc" -eq 0 ] && [ -s ai_tmp/t69-spike-commits.txt ]; then
    while IFS= read -r spike_commit; do
      git merge-base --is-ancestor "$spike_commit" HEAD
      ancestor_head_rc=$?
      if [ "$ancestor_head_rc" -eq 1 ]; then echo "spike ${spike_commit} not-ancestor-of-HEAD: exit 0"; else echo "spike ${spike_commit} not-ancestor-of-HEAD: exit 1 (merge-base rc=${ancestor_head_rc})"; fail=1; fi
      git merge-base --is-ancestor "$spike_commit" "${base}^{commit}"
      ancestor_base_rc=$?
      if [ "$ancestor_base_rc" -eq 1 ]; then echo "spike ${spike_commit} not-ancestor-of-base: exit 0"; else echo "spike ${spike_commit} not-ancestor-of-base: exit 1 (merge-base rc=${ancestor_base_rc})"; fail=1; fi
    done < ai_tmp/t69-spike-commits.txt
  else
    echo "spike rev-list non-empty: exit 1"
    fail=1
  fi
fi

just check 2>&1 | tee ai_tmp/t69-just-check.txt; rc=$?; echo "just check: exit $rc"
last_line=$(tail -n 1 ai_tmp/t69-just-check.txt)
if [ "$rc" -eq 0 ] && [ "$last_line" = 'All checks passed and the worktree is unchanged.' ]; then echo "just check final line: exit 0"; else echo "just check final line: exit 1"; fail=1; fi
status_out=$(git status --short --untracked-files=all)
status_rc=$?
if [ "$status_rc" -eq 0 ] && [ -z "$status_out" ]; then echo "worktree clean: exit 0"; else echo "worktree clean: exit 1"; fail=1; fi
echo "verification aggregate: exit $fail"
exit "$fail"
```

## Open points

Since the scope cut of 2026-12-15, "ruled at Stop 4" below names an answer the maintainer
gave on 2026-12-12 that is now input to `T71`, not a settled decision. Where a point names
decision `0033` or `docs/explanation/distributed-tracing.md`, neither exists in the tree.

- **Attachment point (one version of a record vs the record slot, per Stop 1; pocket not
  studied) and shed retention (retain primary vs drop, per Stop 1) (`SupersededRecord`
  and `DeadLetter`, alongside `T39`'s read-only operator listing):** put to the maintainer
  at Stop 1 (step 3) and ruled at Stop 4 (step 11).
- **Standards and split systems inventory:** confirmed at Stop 1 (step 3).
- **The option itself (A, B, C, D or an option found by research):** ruled at Stop 4
  (step 11), informed by both the research and the spike.
- **Supersede, deferral, redelivery, dead-letter and lease-read recovery semantics
  (Question 4's six worked cases):** ruled at Stop 4 (step 11).
- **Batch publish and batch pull span links and link-truncation policy (Question 5):**
  ruled at Stop 4 (step 11).
- **Service-side spans driven by pure outcomes vs a `libpachinko` effect trait
  (Question 6):** ruled at Stop 4 (step 11); a new kind of effect in `libpachinko` needs
  a decision record first (`AGENTS.md` invariant 2, decision `0003`) plus a ban in
  `libpachinko` (`crates/libpachinko/clippy.toml` `disallowed-*` entry or crate ban in
  `scripts/check-effects.sh`) and a fixture line in `tests/fixtures/effects-violation/`
  (decision `0008`).
- **Wire format, precedence, reserved keys, duplicate/missing fields, W3C-invalid vs
  HTTP-invalid handling, refusal order (decision `0025`), byte/memory limits under
  `NeverRefusedForCapacity`, sampling and baggage policy (Question 7):** ruled at Stop 4
  (step 11).
- **Spike scope, path allowlist, pure-data `libpachinko` plumbing (if any), compatible
  OpenTelemetry crate versions on `rustc 1.99.1` / `tracing 0.1.44` / `axum 0.8.9`
  (hypothesis until built), `CARGO_HOME` location, exporter choice, optional `T69-1b`
  review, and separate push of `spike/t69-trace-propagation`:** confirmed at Stop 3
  (step 9).
- **Whether decision `0033` is written in T69 or in a follow-up, and whether `T70` and
  `T71` are drafted for Stop 5 approval:** settled at Stop 4 (step 11) and Stop 5
  (step 12), each fetching `origin/quint-spec` first to confirm each number is still free
  and reporting any collision without renumbering.
- **Ordering against in-flight tickets `T48`, `T51`, `T52` and `T60` (closed 2026-12-12 at
  Stop 4):** `T48` and `T51` (plus `T46` and `T47`) have merged onto `origin/quint-spec`
  at `5d4b9fb`; `T52` and `T60` remain open. Stop 4 ruled one vertical follow-up ticket
  `T70` ordered after `T60` (which carries `T52` transitively) and `T69`. Changed by the
  scope cut of 2026-12-15: `T70` is a draft held on `T60` and `T71`, and `T71` reviews the
  research.
- **OpenTelemetry messaging attribute inventory (T69-1 round 2):** step 4 asked for the
  required and recommended messaging attributes; the survey did not record them, so
  Options D and E are put to Stop 4 without that inventory. Read them from the
  OpenTelemetry messaging conventions before any D or E work, or before Stop 4 if the
  maintainer asks.
- **NATS `.NET` context propagation (T69-1 round 2):** a round-2 reviewer cites the
  `nats.net` `v3.0.0` OpenTelemetry guide as documenting publish injection and receive
  extraction (and `v2.6.0` source for the earlier `ActivitySource`). Citing it would move
  the official-client messaging-propagation subtotal from `6 / 15` to `7 / 15`; left
  `not verified` in this round.
- **No external fetch before Stop 1 (T69-2 `M19`):** still unproven. The cancelled
  `rustup` sync recorded in the step 2 re-read may have reached its distribution server, so
  this acceptance criterion is not marked as met.
- **Two wire values the Stop 4 ruling did not name (T69-2 `M01`, `M02`; closed
  2026-12-15):** on 2026-12-15 the maintainer ruled `"Refuse with 400 (Recommended)"` for
  an explicit `"tracestate": null` inside `trace_context` and
  `"Header-safe ASCII only (Recommended)"` (printable ASCII `0x20` to `0x7E`, space
  included, and horizontal tab `0x09` stored uninterpreted; any other character refused
  `400` in the route check) for characters after the 55-byte prefix of a future-version
  `traceparent`. Both answers are recorded in `T70`'s draft and in the two documents
  withdrawn the same day (readable at `1bdc169`), and are input to `T71`.
- **Inward-only guard scope limit (`T69-2` round 2 `B06`):** `T69`'s Verification
  inward-only guard over `docs/explanation/distributed-tracing.md` misses bare email
  autolinks and Markdown links split across lines; the guard is intentionally not widened
  here. Direct inspection by eye of `docs/explanation/distributed-tracing.md` confirmed
  that no bare email autolink and no outward link split across lines existed on the page
  before it was withdrawn on 2026-12-15 (the only `@` on the page is `@guarantee TickReportsLeasesAndCounts`, and the
  only wrapped link label points to an inward `#` heading on the same page).

## Hand-back notes

### Maintainer approval (2026-12-11, at `c69f7d1`)

- On 2026-12-11, at draft commit `c69f7d1`, the maintainer approved T69 as written:
  - Draft approval: `"Approve as written (Recommended)"`
  - To `"Keep the spike before the ruling?"`: `"Spike before ruling (Recommended)"`

### Baseline and draft gate (step 1, manager-run locally)

The cloud clone holds no `just`, `prek`, `typos` or `codex` binaries and no local cargo
registry cache, so the manager ran step 1 locally (`just initialize` was not re-run in
the cloud clone):

- `PATH="$HOME/.cargo/bin:$PATH" just initialize` exited `0` in the local worktree on
  2026-12-10.
- Baseline `just check` at `6778e9b` (untouched `origin/quint-spec`, 2026-12-10, exit `0`)
  ended `All checks passed and the worktree is unchanged.`
- Draft gate at `c69f7d1`: `just check-docs` exited `0`
  (`Validated 57 pages and 58 canonical topics.`) and `just check` exited `0`, ending
  `All checks passed and the worktree is unchanged.`

### The re-read (step 2, offline at `c69f7d1` over `origin/quint-spec` `6778e9b`)

Every item under "What exists today" and "The tickets a change would touch" was re-read
offline against the tree at `c69f7d1` (base `origin/quint-spec` `6778e9b`):

- **`tracing` dependency and usage — confirmed.** Root `Cargo.toml` and
  `crates/pachinko/Cargo.toml` carry `tracing` (`0.1.44`, `default-features = false`,
  `features = ["std"]`) and `tracing-subscriber` (`0.3.23`, `default-features = false`,
  `features = ["fmt", "std"]`) with the decision-0007 note (`fmt` to stderr only, no
  `#[instrument]`). `crates/pachinko/src/serve.rs` configures
  `tracing_subscriber::fmt().with_writer(io::stderr).with_max_level(config.log_level())`
  from `--log-level` alone. Only `tracing::{debug,info,warn,error}!` events exist across
  `crates/pachinko/src/{actor.rs,http.rs,serve.rs}`; no `tracing::span!` or trace header
  extraction exists. `crates/libpachinko/Cargo.toml` has `thiserror` as its sole normal
  dependency. No OpenTelemetry crate appears in `Cargo.toml`, `Cargo.lock`,
  `crates/*/Cargo.toml`, `fuzz/Cargo.toml` or `loadgen/Cargo.toml`, and `grep` finds zero
  occurrences of `traceparent`, `tracestate` or `OpenTelemetry` across `docs/`, `crates/`,
  `docs/specs/`, `double/` and `quint/`.
- **Records, pockets, opaque payloads, routes, unknown fields and limits — confirmed.**
  `Pocket`, `Record`, `SupersededRecord` and `DeadLetter` in `docs/specs/pachinko.allium`
  carry no headers, attributes or metadata; the Vocabulary in `pachinko.allium` and
  `docs/project/terminology.md` fixes `Payload`, `Record` ("Never message"), `Publisher`
  ("Never producer"), `Consumer` ("Never holder, subscriber or worker") and `Dead letter`
  ("Never poison message"). `Publication`, `HeldRecord`, `MarkedRecord`, `RecordView`,
  `PullOutcome::Batch` and `LeaseView` in `crates/libpachinko/src/` carry no metadata or
  trace context. All six JSON request structs (`PublishBody` and `PullBody` in
  `crates/pachinko/src/http.rs`, `BatchBody` and `BatchRow` in
  `crates/pachinko/src/http/batch.rs`, `SettleBody` and `LeaseBody` in
  `crates/pachinko/src/http/leases.rs`) carry `#[serde(deny_unknown_fields)]`.
  `crates/pachinko/src/config.rs` defaults match `--max-body-bytes` (`16_777_216`),
  `--max-batch-rows` (`1000`), `--max-payload-bytes` (`1_048_576`), `--max-pull-batch`
  (`100`) and `--request-timeout-ms` (`30_000`). `BoundedJson` in
  `crates/pachinko/src/http.rs` reads `Content-Length`, buffers up to `--max-body-bytes`,
  and delegates to `axum::Json` (which checks `Content-Type`). `crates/pachinko/src/serve.rs`
  serves via `axum::serve(listener, routes)` with no custom `hyper` header-limit overrides.
- **Mapping onto `docs/specs/pachinko.allium`, lease-read caveat and `T39` — confirmed.**
  All three surfaces (`Publishing`, `Consuming`, `Timekeeping`) and all named publish,
  pull, hold, mark, release, lapse, requeue, supersede, consume, dead-letter and decay
  rules match the tree. `crates/pachinko/src/actor.rs` (`fn pull`) skips a pull when
  `reply.is_closed()`, confirming that lease-read recovery applies only to a pull that
  took effect while its lease is still active. `tickets/T39-decide-q2-q6.md` confirms the
  2026-11-24 ruling verbatim: "An operator lists both shed queues, read-only. There is no
  replay and no consuming."
- **Effects boundary, pure outcomes, runtime and decisions — confirmed.** `libpachinko`
  defines `Clock`, `LeaseIds` and `PocketRecords`; `PublishOutcome::Superseded` documents
  and folds both `Supersede` and `DeferBehindHeldVersion`; `Queue::release` returns
  `Result<(PocketFate, Lease), LeaseActionError>` and `TickReport` returns `lapsed`,
  `decayed_superseded` and `decayed_dead_letters` without per-record `Freed` transitions.
  `crates/libpachinko/clippy.toml` (`reason = "effect: ..."`), `scripts/check-effects.sh`
  (crate bans) and `tests/fixtures/effects-violation/` match decisions `0003` and `0008`.
  Decision `0019` confirms the PR 39 throughput comparison (`99,161` vs `157,715`
  records/s). Decisions `0007` and `0025` match as cited.
- **Handbook, outward links and exclusions — confirmed.** `docs/explanation/prior-art.md`
  carries the 2026-11-12, 2026-12-05 and 2026-12-09 (plus 2026-12-10 SeaweedFS source)
  readings; `docs/reference/documentation-contract.md` lists the four outward-link pages;
  `lychee.toml` sets `cache = true` and `accept = [200, 204, 206, 429]`;
  `docs/project/purpose-and-scope.md` keeps persistence, authentication and TLS out of
  scope.
- **The tickets a change would touch (`tickets/README.md` at `c69f7d1`) — confirmed,
  none moved since draft:** `T51` (`todo`), `T52` (`todo`), `T60` (`todo`, holding
  decision `0030`), `T54` (`done`, merged), `T48` (`todo`) and `T39` (`deferred`).
- **HTTP header-handling item (`axum 0.8.9`, `hyper 1.12.0`, `http 1.5.0`,
  `httparse 1.10.1` pinned in `Cargo.lock`) — established locally by the manager at
  `6badb66` (see below).** The cloud clone holds no local cargo registry cache
  (`CARGO_HOME/registry/src` is absent) and no `just` binary, so the manager ran the
  offline registry read and the uncommitted `ai_tmp/t69_header_probe.py` probe locally.
- **Incidental sandbox note (step 2):** while checking `rust-toolchain.toml`
  (`channel = "1.99.1"`), an accidental `rustc --version` invocation inside the worktree
  triggered `rustup` to start syncing `1.99.1-x86_64-unknown-linux-gnu` into
  `/opt/rustup/toolchains/` (outside the worktree) before the command was cancelled. No
  crate, web page or external documentation source was fetched, and no file inside the
  worktree changed. Whether that `rustup` sync contacted its distribution server before it
  was cancelled was not established, so the acceptance statement "No external fetch
  occurred before Stop 1 except step 1's `just initialize`" is unproven for this
  invocation and is recorded as a possible deviation. It is distinct from the manager's
  offline registry read at `6badb66`.

### Step 2 manager results (at `6badb66`, 2026-12-11)

#### Gate at `6badb66`, 2026-12-11

- `just check-docs` exited `0`: `Validated 57 pages and 58 canonical topics.`
- `just check` exited `0`, ending `All checks passed and the worktree is unchanged.`
- `git status --short --untracked-files=all` was empty.

#### Offline registry read at `6badb66`, 2026-12-11, local `~/.cargo/registry`

- `hyper-1.12.0` `src/proto/h1/io.rs:23`:
  `pub(crate) const DEFAULT_MAX_BUFFER_SIZE: usize = 8192 + 4096 * 100;` (`417,792` bytes)
- `hyper-1.12.0` `src/proto/h1/io.rs:213`: `max_buf_size ({}) reached, closing`
- `hyper-1.12.0` `src/proto/h1/role.rs:31`:
  `pub(crate) const DEFAULT_MAX_HEADERS: usize = 100;`
- `hyper-1.12.0` `src/proto/h1/role.rs:500`:
  `Kind::Parse(Parse::TooLarge) => StatusCode::REQUEST_HEADER_FIELDS_TOO_LARGE`
- The service never calls `set_max_buf_size` or a max-headers setter
  (`crates/pachinko/src/serve.rs:350` is plain `axum::serve`).

#### Probe `ai_tmp/t69_header_probe.py` (uncommitted) after `just build` exit `0`, at `6badb66`, 2026-12-11

Run with `python3` (exit `0`), `SERVER listening on 127.0.0.1:<port>`:

- `CASE 1_valid_traceparent`: `200 OK` `content-type: application/json`
  `content-length: 21` `connection: close` `{"outcome":"created"}`
- `CASE 2_http_valid_w3c_invalid`: `200 OK` `content-type: application/json`
  `content-length: 24` `connection: close` `{"outcome":"superseded"}`
- `CASE 3_duplicate_traceparent`: `200 OK` `content-type: application/json`
  `content-length: 24` `connection: close` `{"outcome":"superseded"}`
- `CASE 4_http_invalid_ctrl_byte`: `400 Bad Request` `connection: close`
  `content-length: 0` (empty body, not pachinko's JSON error envelope)
- `CASE 5_http_invalid_header_name`: `400 Bad Request` `connection: close`
  `content-length: 0` (empty body, not pachinko's JSON error envelope)
- `CASE 6a_oversized_tracestate_16k`: `200 OK` `content-type: application/json`
  `content-length: 24` `connection: close` `{"outcome":"superseded"}`
- `CASE 6b_oversized_tracestate_64k`: `200 OK` `content-type: application/json`
  `content-length: 24` `connection: close` `{"outcome":"superseded"}`
- `CASE 6c_oversized_tracestate_450k`: `200 OK` `content-type: application/json`
  `content-length: 24` `connection: close` `{"outcome":"superseded"}`
- `CASE 6d_too_many_headers_110`: `431 Request Header Fields Too Large`
  `connection: close` `content-length: 0` (empty body)

Observations from the probe:

- Cases 2 and 3 prove the service neither validates nor deduplicates a `traceparent`
  header today: it does not read the header at all.
- Cases 4 and 5 prove that HTTP-syntactically invalid headers (a control byte in a header
  value or a space in a header name) are rejected directly by `hyper`'s HTTP/1.1 parser
  with an empty-body `400 Bad Request` before any `axum` handler runs — distinct from Case 2,
  where an HTTP-valid header carrying a W3C-invalid value reaches the handler and is
  ignored (`200 OK`). A JSON `400 bad_request` for a W3C-invalid value is only proposed,
  for a stored JSON field under Option C.
- Case 6d proves that exceeding `DEFAULT_MAX_HEADERS` (`100`) is rejected directly by
  `hyper` with an empty-body `431 Request Header Fields Too Large`.
- **Observed and unexplained (`CASE 6c_oversized_tracestate_450k`):** a `450,000`-byte
  `tracestate` header value was accepted with `200 OK {"outcome":"superseded"}` even
  though `hyper-1.12.0` `src/proto/h1/io.rs:23` defines
  `DEFAULT_MAX_BUFFER_SIZE = 8192 + 4096 * 100` (`417,792` bytes). Because this cloud
  clone has no local cargo registry cache, the read-buffer check around
  `hyper-1.12.0` `src/proto/h1/io.rs:213` and `axum`/`hyper-util`'s server builder could
  not be inspected offline here; this behaviour is recorded as observed and unexplained
  rather than guessed.

### Stop 1 answers and review delta (step 3, 2026-12-11)

Maintainer answers received through the question dialog on 2026-12-11:

- **Q1, attachment point.**
  - *Question:* The 2026-12-10 request says "a context field stored with the pocket and
    returned on pull", whereas in `docs/specs/pachinko.allium`, `Supersede`,
    `DeferBehindHeldVersion`, `DropStalePublish`, `RequeueUnsettledRecord`,
    `SupersedeUnsettledHeldVersion`, `ConsumeAcked*` and `DeadLetterNacked*` act on
    records and on versions of a record (and a held record with a deferred version carries
    two versions at once). Should the research and Options B/C/D evaluate context attached
    to a pocket, a record slot, one version of a record, or compare all three?
  - *Maintainer answer (2026-12-11):* `"option 1, but only look at per version and record. When I said pocket I meant record."`
  - *Scope fixed by Q1:* The 2026-12-10 request's "stored with the pocket" meant the
    record, per the maintainer (the Context quote of the request stays verbatim). Options
    B, C and D, the worked cases and the mixed batch compare **two** attachments: **one
    version of a record** (the primary candidate) and **the record slot**. Pocket-level
    attachment is **not** studied.
- **Q2, shed retention (`SupersededRecord` and `DeadLetter`).**
  - *Question:* Given `T39`'s 2026-11-24 ruling ("An operator lists both shed queues,
    read-only. There is no replay and no consuming.", `tickets/T39-decide-q2-q6.md`,
    `status: deferred`), should Options B/C/D evaluate retaining trace context on
    `SupersededRecord` and `DeadLetter`, dropping it on shed, or comparing both?
  - *Maintainer answer (2026-12-11):* `"Compare both, retain primary (Recommended)"`
  - *Scope fixed by Q2:* Compare retaining trace context on `SupersededRecord` and
    `DeadLetter` (bounded per version, cleared on decay) against dropping it on shed, with
    retention as the primary candidate. Carry forward the point from the manager's outside
    read (Codex Astra, `gpt-6-astra`, 2026-12-11): per-version caps plus decay do not
    bound aggregate memory under `NeverRefusedForCapacity`, because live records stay
    unbounded — that is the strongest case for dropping. Note also that the shed reader is
    still an open question in the specification and `T39` is deferred, so retention does
    not settle the reader's interface.
- **Q3, sources (standards and split queues/brokers inventory, including Pro editions).**
  - *Question:* Confirm reading the six primary standards (W3C Trace Context, W3C Baggage,
    W3C Trace Context AMQP draft, W3C Trace Context MQTT draft, OpenTelemetry messaging
    semantic conventions plus SDK span-link limits, CloudEvents distributed-tracing
    extension) and surveying the 15 split queues and brokers (`Apache Kafka`,
    `RabbitMQ (AMQP 0-9-1)`, `RabbitMQ (AMQP 1.0)`, `NATS JetStream`, `AWS SQS`, `AWS SNS`,
    `Google Cloud Pub/Sub`, `Azure Service Bus`, `Redis Streams`, `BullMQ`, `Celery`,
    `Sidekiq`, `Temporal`, `River`, `Oban`), and state whether paid/Pro editions are in
    scope where primary docs distinguish their tracing features.
  - *Maintainer answer (2026-12-11):* `"Confirm, Pro editions in (Recommended)"`
  - *Scope fixed by Q3:* Read all six standards and all 15 split system rows. Include paid
    or Pro editions (River Pro, Oban Pro, BullMQ Pro, Sidekiq Pro/Enterprise, and others)
    where official primary docs distinguish their tracing features.
- **Q4, the rest (Question 4 nack mapping, Question 6 service-side spans comparison, and
  inward-only links on `docs/explanation/distributed-tracing.md`).**
  - *Question:* Confirm (a) that Question 4 covers supersede, deferral, release or lapse
    redelivery, dead-lettering and lease-read recovery (a nack dead-letters the version
    and never redelivers it); (b) that Question 6 compares service-only instrumentation in
    `crates/pachinko` driven by `libpachinko`'s pure outcomes against a new `libpachinko`
    effect trait, beside Option C; and (c) that `docs/explanation/distributed-tracing.md`
    links inward only, leaving `docs/reference/documentation-contract.md` unchanged.
  - *Maintainer answer (2026-12-11):* `"Confirm (a), (b) and (c) (Recommended)"`
- **Review delta at the maintainer's instruction (2026-12-11):**
  - *Maintainer instruction (2026-12-11):* `"When appropriate, have Codex Astra perform a reviews, in addition to Sol."`
  - *Delta from the ticket's Sol-only text:* At checkpoints `T69-1` (step 7) and `T69-2`
    (step 13), the manager runs Codex Astra (`gpt-6-astra`) beside Codex Sol
    (`gpt-6.2-sol`), both lenses, and triages both. The review wording in the ticket's
    steps is left unedited; this hand-back entry records the delta.

### Step 4 primary-source readings (2026-12-11)

All sources below were read directly on 2026-12-11 (read-only, sending nothing about this
repository; raw downloads kept in gitignored `ai_tmp/t69_research/`). Every URL is a
whole-page address with no heading fragment. No system was installed or run. Nothing here
relies on a tool summary or memory; where a host blocked automated reads or a primary page
was silent, that gap is marked `not verified` or `not found`.

#### Standards and specifications (6 of 6; not classified `(a)`–`(f)`)

1. **`W3C Trace Context`**
   - *Primary sources (read 2026-12-11):*
     - `https://www.w3.org/TR/trace-context/` (W3C Recommendation 23 November 2021).
     - `https://www.w3.org/TR/trace-context-2/` (W3C Candidate Recommendation Draft 28 March 2024).
   - *Verbatim evidence:*
     - Status: `"W3C Recommendation 23 November 2021"` (`trace-context`); Level 2 adds the
       `random-trace-id` bit (`0x02`) and states `"The tracestate HTTP header MUST NOT be used for any properties that are not defined by a tracing system. [ BAGGAGE ] MAY be used for defining and propagating such application level properties."` (`trace-context-2`).
     - Wire format and widths (`trace-context`): `"version = 2HEXDIGLC ; this document assumes version 00. Version ff is forbidden"`, `"version-format = trace-id \"-\" parent-id \"-\" trace-flags"`, `"trace-id = 32HEXDIGLC ; 16 bytes array identifier. All zeroes forbidden"`, `"parent-id = 16HEXDIGLC ; 8 bytes array identifier. All zeroes forbidden"`, `"trace-flags = 2HEXDIGLC ; 8 bit flags. Currently, only one bit is used."`
     - Malformed/missing header handling: `"If the trace-id value is invalid (for example if it contains non-allowed characters or all zeros), vendors MUST ignore the traceparent."`; `"If the vendor failed to parse traceparent , it MUST NOT attempt to parse tracestate . Note that the opposite is not true: failure to parse tracestate MUST NOT affect the parsing of traceparent ."`; `"If a tracestate header is received without an accompanying traceparent header, it is invalid and MUST be discarded."`
     - `tracestate` limits and truncation: `"There can be a maximum of 32 list-member s in a list ."`; `"Vendors SHOULD propagate at least 512 characters of a combined header."`; `"In a situation where tracestate needs to be truncated due to size limitations, the vendor MUST truncate whole entries. Entries larger than 128 characters long SHOULD be removed first. Then entries SHOULD be removed starting from the end of tracestate ."` Keys are up to 256 characters (`a-z`, `0-9`, `_`, `-`, `*`, `/`, plus `@` for multi-tenant `tenant-id@system-id`); values are up to 256 printable ASCII characters (`0x20` to `0x7E` excluding `,` and `=`).
     - Mutation and forwarding vs participating: `"At a minimum they MUST propagate the traceparent and tracestate headers and guarantee traces are not broken. This behavior is also referred to as forwarding a trace."`; `"If the value of the traceparent field wasn't changed before propagation, tracestate MUST NOT be modified as well."`; `"Proxies or messaging middleware MAY decide not to modify the traceparent headers but remove invalid headers or add additional information to tracestate ."`
     - Sampling and Denial of Service (Section 3.2.2.5 and Section 7.2): `"These flags are recommendations given by the caller rather than strict rules to follow for three reasons: Trust and abuse; Bug in the caller; Different load between caller service and callee service might force callee to downsample."`; `"When distributed tracing is enabled on a service with a public API and naively continues any trace with the sampled flag set, a malicious attacker could overwhelm an application with tracing overhead, forge trace-id collisions that make monitoring data unusable, or run up your tracing bill with your SaaS tracing vendor."`

2. **`W3C Baggage`**
   - *Primary source (read 2026-12-11):*
     - `https://www.w3.org/TR/baggage/` (W3C Candidate Recommendation Snapshot 30 May 2024).
   - *Verbatim evidence:*
     - Status and scope: `"W3C Candidate Recommendation Snapshot 30 May 2024"`; `"This specification defines a standard for representing and propagating a set of application-defined properties associated with a distributed request or workflow execution. This is independent of the Trace Context specification."`
     - Format and limits: `"Header name: baggage"` (comma-separated `key=value` list-members with optional `;property` metadata); `"Condition 1: The resulting baggage-string contains 64 list-members or less. Condition 2: The resulting baggage-string is of size 8192 bytes or less."`; `"If a platform cannot propagate all baggage, it MUST NOT propagate any partial list-members. If there are multiple baggage headers, all limits apply to the combination of all baggage headers and not each header individually."`
     - Security and privacy (Sections 4.1 and 5.1): `"Application owners should either ensure that no proprietary or confidential information is stored in baggage, or they should ensure that baggage isn't present in requests that cross trust-boundaries."`; `"The main purpose of this header is to provide additional system-specific information to other systems within the same trust-boundary. The baggage header may contain any value in any of the keys. As such, the baggage header can contain user-identifiable data, however no key or its value or properties is given semantic meaning by this specification."`

3. **`W3C Trace Context AMQP`**
   - *Primary source (read 2026-12-11):*
     - `https://w3c.github.io/trace-context-amqp/` (dated `04 November 2025`).
   - *Verbatim evidence:*
     - Status (abandoned): `"This document is merely a W3C -internal document. It has no official standing of any kind and does not represent consensus of the W3C Membership."` and `"This document was abandoned. DO NOT USE."`
     - Historical placement and intermediary rule: `"Fields traceparent and tracestate SHOULD be added to the message in the application-properties section by message publisher. Once the message has been created, it's no longer permissible to edit the bare message. So if it were necessary to annotate the message inside the middleware as it transits, that MUST happen in the “message-annotations” section, using the “application-properties” as a base. Message reader SHOULD construct the full trace context by reading traceparent and tracestate fields from the “message-annotations” first and if not exist - from “application-properties”."`
     - Historical storage privacy and batching notes: `"Long-term storing of traceparent and tracestate fields may require additional handling of security and privacy as that may not be covered by \"in-flight\" data exemptions."`; `"The specification defines a binding to the AMQP \"message format 0\", ... but does not provide any further detail on HOW those messages are being transferred."`; left read-operation tracing as `"TODO: do we need to define a way to specify trace context of read operation?"`

4. **`W3C Trace Context MQTT`**
   - *Primary source (read 2026-12-11):*
     - `https://w3c.github.io/trace-context-mqtt/` (dated `04 November 2025`).
   - *Verbatim evidence:*
     - Status (abandoned): `"This document is merely a W3C -internal document. It has no official standing of any kind and does not represent consensus of the W3C Membership."` and `"This document was abandoned. DO NOT USE."`
     - Historical placement: `"Starting MQTT Version 5.0 MQTT defines a message as a payload with the associated User Properties. User properties MUST be used to propagate trace context and MUST follow the following convention."` (under lowercase `traceparent` and `tracestate`); non-normative MQTT v3 recommendation placed `"traceparent"` and `"tracestate"` on the outermost JSON object.

5. **`OpenTelemetry messaging semantic conventions`** (plus SDK span limits and sampler defaults)
   - *Primary sources (read 2026-12-11):*
     - `https://github.com/open-telemetry/semantic-conventions/blob/main/docs/messaging/messaging-spans.md` (published at `https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/`).
     - `https://github.com/open-telemetry/opentelemetry-specification/blob/main/specification/trace/sdk.md` (published at `https://opentelemetry.io/docs/specs/otel/trace/sdk/`).
     - `https://github.com/open-telemetry/opentelemetry-specification/blob/main/specification/configuration/sdk-environment-variables.md` (published at `https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/`).
   - *Verbatim evidence:*
     - Status: `"**Status**: [Development][DocumentStatus]"` (`messaging-spans.md`).
     - Creation context vs transport tracing: `"Messaging systems themselves may trace messages as the messages travels from producers to consumers. Such tracing would cover the transport layer but would not help in correlating producers with consumers. To be able to directly correlate producers with consumers, another context that is propagated with the message is required."`; `"A producer SHOULD attach a message creation context to each message. If possible, the message creation context SHOULD be attached in such a way that it cannot be changed by intermediaries."`; `"This document does not specify the exact mechanisms on how the creation context is attached/extracted to/from messages. Future versions of these conventions will give clear recommendations, following industry standards including, but not limited to Trace Context: AMQP protocol and Trace Context: MQTT protocol once those standards reach a stable state."`
     - Operations and span kinds: `create` (`PRODUCER`, `"\"Create\" spans always refer to a single message and are used to provide a unique creation context for messages in batch sending scenarios."`); `send` (`"PRODUCER if the context of the \"Send\" span is used as creation context, otherwise CLIENT."`); `receive` (`CLIENT`); `process` (`CONSUMER`); `settle` (`CLIENT`).
     - Links vs parent: `"The \"Send\" span SHOULD always link to the creation context that was injected into a message either from a \"Create\" span or as a custom creation context."`; `"\"Receive\" span SHOULD link to the message's creation context."`; `"For each message it accounts for, the \"Settle\" span MAY link to the creation context"`; `"It is NOT RECOMMENDED to use the message creation context as the parent of \"Process\" span by default if \"Process\" span is created in the context of another span"`; default behavior links `"Process"` to the message creation context.
     - Per-message batch attributes: `"If the attribute value is the same for all messages in the batch, the instrumentation SHOULD set such attribute on the span representing the batch operation. If the attribute values vary, the instrumentation SHOULD set such attributes on links describing individual messages."`
     - SDK span-link count limit (`sdk.md` and `sdk-environment-variables.md`): `"LinkCountLimit (Default=128) - Maximum allowed span link count;"`, `"AttributePerLinkCountLimit (Default=128) - Maximum allowed attribute per span link count;"`, `"OTEL_SPAN_LINK_COUNT_LIMIT | Maximum allowed span link count | 128"`, `"There SHOULD be a message printed in the SDK's log to indicate to the user that an attribute, event, or link was discarded due to such a limit. To prevent excessive logging, the message MUST be printed at most once per span"`.
     - SDK default sampler (`sdk.md` and `sdk-environment-variables.md`): `"The default sampler is ParentBased(root=AlwaysOn)."` (`OTEL_TRACES_SAMPLER` default `"parentbased_always_on"`).

6. **`CloudEvents distributed-tracing extension`**
   - *Primary sources (read 2026-12-11):*
     - `https://github.com/cloudevents/spec/blob/main/cloudevents/extensions/distributed-tracing.md`
     - `https://github.com/cloudevents/spec/blob/main/cloudevents/extensions/README.md`
     - `https://github.com/cloudevents/spec/blob/main/cloudevents/bindings/http-protocol-binding.md`
   - *Verbatim evidence:*
     - Status: `extensions/README.md` lists `Distributed Tracing` under documented extensions and warns `"The attributes defined in this document have no official standing and might be changed, or removed, at any time."`
     - Attributes and origin-vs-hop rule (`distributed-tracing.md`): defines `traceparent` and `tracestate` attributes; `"The Distributed Tracing Extension is not intended to replace the protocol specific headers for tracing"`; `"Given a multi hop event transmission, the Distributed Tracing Extension, if used, MUST carry the trace information of the starting trace of the transmission. In other words, it MUST NOT carry trace information of each individual hop, since this information is usually carried using protocol specific headers, understood by tools like OpenTelemetry."`
     - HTTP binding (`http-protocol-binding.md` and `distributed-tracing.md`): binary content mode maps CloudEvents attributes to HTTP headers `"prefixed with ce-"` (example in `distributed-tracing.md` sends `-H 'ce-traceparent: ...'` alongside protocol-level `-H 'traceparent: ...'` and `-H 'tracestate: ...'`); structured and batched content modes carry attributes in the JSON event envelope.

#### Queues and brokers (15 of 15 split rows, including Pro editions)

1. **`Apache Kafka`** — Categories: **`(a) + (e)`**
   - *Primary sources (read 2026-12-11):*
     - `https://kafka.apache.org/43/implementation/message-format/`
     - `https://github.com/apache/kafka/releases/tag/0.11.0.0` (annotated tag object date `2017-06-28`)
     - `https://github.com/apache/kafka` (code search: `0` matches for `traceparent`; `io.opentelemetry.proto` used for KIP-714 client metrics, not traces)
     - `https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/kafka/kafka-clients/kafka-clients-2.6/library/README.md`
   - *Verbatim evidence:*
     - Carrier: `"Record Header: headerKeyLength: varint headerKey: String headerValueLength: varint Value: byte[]"` and `"The order of headers in a record is preserved when producing and consuming."` (`message-format`, introduced in format v2 in Kafka `0.11.0.0`, tagged `2017-06-28`).
     - Spans and arrival: `apache/kafka` core broker and official Java client emit no distributed tracing spans (`0` `traceparent` matches); separate contrib `opentelemetry-kafka-clients-2.6` provides `"Library instrumentation for Kafka Clients version 2.6 and higher"`.
     - Compaction note: `message-format` documents batch metadata preservation on compaction (`"On compaction, we preserve the first and last offset/sequence numbers from the original batch when the log is cleaned"`) and is silent on per-record header retention during compaction (`not found` on the page read).

2. **`RabbitMQ (AMQP 0-9-1)`** — Categories: **`(b) + (e) + (f)`**
   - *Primary sources (read 2026-12-11):*
     - `https://github.com/rabbitmq/rabbitmq-dotnet-client/blob/main/projects/RabbitMQ.Client.OpenTelemetry/README.md`
     - `https://github.com/rabbitmq/rabbitmq-dotnet-client/releases/tag/v7.0.0` (published `2024-11-06`)
     - `https://github.com/rabbitmq/rabbitmq-java-client/releases/tag/v5.19.0` (published `2023-09-27`)
     - `https://github.com/rabbitmq/rabbitmq-java-client/blob/main/src/main/java/com/rabbitmq/client/observation/micrometer/MicrometerObservationCollector.java`
     - `https://www.rabbitmq.com/docs/firehose`
     - `https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/rabbitmq-2.7/README.md`
   - *Verbatim evidence:*
     - Carrier: AMQP 0-9-1 `BasicProperties.headers` map (`MicrometerObservationCollector.java`: `properties.getHeaders()` / `builder.headers(headers)`).
     - Official `.NET` client (`(b)`): `rabbitmq-dotnet-client` `v7.0.0` (`2024-11-06`) release notes: `"Add OpenTelemetry support via ActivitySource"` (PR `#1261`) and `"Adding proper OpenTelemetry integration"` with registration helpers and context propagation; opt-in via `.AddRabbitMQInstrumentation()`.
     - Official Java client (`(f)`): `rabbitmq-java-client` `v5.19.0` (`2023-09-27`): `"This is a minor release with support for Micrometer Observation"` (non-OTel Micrometer Observation tracing API, opt-in; bridges to OTel/Brave).
     - Broker and contrib (`(e)`): `rabbitmq/rabbitmq-server` has `0` `opentelemetry`/`traceparent` matches; Firehose (`docs/firehose`) is opt-in wire-tap debugging (`"an exchange to which publish- and delivery-notifications should be CCed"`), not distributed tracing spans. Separate contrib `opentelemetry-java-instrumentation` `rabbitmq-2.7` instruments AMQP 0-9-1 clients.

3. **`RabbitMQ (AMQP 1.0)`** — Categories: **`(f)`** *(contrib `(e)` `not verified`)*
   - *Primary sources (read 2026-12-11):*
     - `https://github.com/rabbitmq/rabbitmq-amqp-java-client/blob/main/src/main/java/com/rabbitmq/client/amqp/observation/micrometer/PublishContext.java`
     - `https://github.com/rabbitmq/rabbitmq-amqp-java-client/blob/main/src/main/java/com/rabbitmq/client/amqp/observation/micrometer/Utils.java`
     - `https://github.com/rabbitmq/rabbitmq-amqp-java-client/blob/main/src/main/java/com/rabbitmq/client/amqp/impl/AmqpEnvironmentBuilder.java`
     - `https://github.com/rabbitmq/rabbitmq-amqp-java-client/releases` (`v0.1.0` published `2024-09-23`, `v1.0.0` published `2026-04-22`)
   - *Verbatim evidence:*
     - Carrier: AMQP 1.0 message annotations prefixed `x-opt-` (`PublishContext.java`: `super((carrier, key, value) -> carrier.annotation(Utils.annotationKey(key), value));`; `Utils.java`: `return "x-opt-" + key;`).
     - Official clients and broker: `AmqpEnvironmentBuilder.java` defaults `observationCollector = Utils.NO_OP_OBSERVATION_COLLECTOR` and provides opt-in `MicrometerObservationCollector` (`(f)`, non-OTel Micrometer Observation API; present from `v0.1.0`, `2024-09-23`). `rabbitmq/rabbitmq-amqp-dotnet-client` has `0` `ActivitySource` matches; `rabbitmq/rabbitmq-server` emits no OTel spans. Dedicated OTel contrib instrumentation `(e)` for RabbitMQ's AMQP 1.0 clients was not found in `open-telemetry/opentelemetry-java-instrumentation` (`not verified`).

4. **`NATS JetStream`** — Categories: **`(b) + (e) + (f)`**
   - *Primary sources (read 2026-12-11):*
     - `https://github.com/nats-io/nats-architecture-and-design/blob/main/adr/ADR-41.md`
     - `https://github.com/nats-io/nats-server/releases/tag/v2.11.0` (published `2025-03-19`)
     - `https://docs.nats.io/release-notes/upgrade-to-2.14` (`v2.14.0` published `2026-04-30`)
     - `https://github.com/nats-io/nats.net/releases/tag/v3.0.0` (published `2026-07-10`)
     - `https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/nats/nats-2.17/library/README.md`
   - *Verbatim evidence:*
     - Carrier: NATS message headers (`traceparent`, `Nats-Trace-Dest`).
     - Server (`(f)`): `ADR-41.md` (`Status: Implemented`, shipped in `nats-server` `v2.11.0`, `2025-03-19`): `"When tracing is activated every subsystem that touches a message will produce Trace Events. These Events are aggregated per server and published to a destination subject."`; `"Messages holding the standard traceparent header as defined by the Trace Context specification can trigger tracing based on the sampled flag"` (opt-in via `Nats-Trace-Dest` or account `msg_trace`; emits native JSON trace events, `0` `opentelemetry` matches in `nats-server`). `upgrade-to-2.14` (`v2.14.0`, `2026-04-30`): `"Traceparent header: The traceparent header is no longer modified by the message tracing."`
     - Official client (`(b)`) and contrib (`(e)`): `nats-io/nats.net` `v3.0.0` (`2026-07-10`) ships opt-in `NATS.Client.OpenTelemetry` (`AddNatsClientInstrumentation()`; experimental `ActivitySource` in `Telemetry.cs` from `2024-03-12`). `nats.go` and `nats.java` have `0` `traceparent`/`opentelemetry` matches; separate contrib `opentelemetry-nats-2.17` `"Provides OpenTelemetry instrumentation for NATS Client"` (`nats.java`).

5. **`AWS SQS`** — Categories: **`(e) + (f)`**
   - *Primary sources (read 2026-12-11):*
     - `https://docs.aws.amazon.com/AWSSimpleQueueService/latest/APIReference/API_SendMessage.html`
     - `https://docs.aws.amazon.com/xray/latest/devguide/xray-services-sqs.html`
     - `https://docs.aws.amazon.com/xray/latest/devguide/document-history.html`
     - `https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/aws-sdk/aws-sdk-2.2/library/README.md`
   - *Verbatim evidence:*
     - Carrier: `API_SendMessage.html`: `"Currently, the only supported message system attribute is AWSTraceHeader . Its type must be String and its value must be a correctly formatted AWS X-Ray trace header string. The size of a message system attribute doesn't count towards the total size of a message."` `xray-services-sqs.html`: `"When both header instrumentations are set, the message system attribute overrides the HTTP trace header."` and `"The trace header is excluded from both Amazon SQS message size and message attribute quotas."` User `MessageAttributes` (max 10) also travel per message.
     - Vendor tracing (`(f)`): SQS propagates `AWSTraceHeader` passively (`xray-services-sqs.html`: non-Lambda consumers must explicitly request `"AWSTraceHeader"` on `ReceiveMessage`). `document-history.html`: `November 20, 2022` (`"You can now view linked traces between message producers, an Amazon SQS queue, and consumers"`); `October 25, 2023` (W3C Trace Context trace IDs supported in X-Ray); `November 21, 2024` (OTLP endpoint); `November 26, 2025` (`"On February 25th, 2026, the AWS X-Ray SDKs/Daemon will enter maintenance mode ... We recommend to migrate to OpenTelemetry."`; end of support `February 25th, 2027`).
     - Contrib OTel (`(e)`): `aws-sdk-2.2/library/README.md`: `"For SQS SendMessageBatch operations, when X-Ray propagation is enabled, the instrumentation also writes each message creation context to that entry's AWSTraceHeader message system attribute. This per-message carrier is separate from the shared HTTP request header and does not consume one of the ten user message attributes."`

6. **`AWS SNS`** — Categories: **`(e) + (f)`**
   - *Primary sources (read 2026-12-11):*
     - `https://docs.aws.amazon.com/sns/latest/dg/sns-active-tracing.html`
     - `https://docs.aws.amazon.com/xray/latest/devguide/document-history.html`
     - `https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/aws-sdk/aws-sdk-2.2/library/README.md`
   - *Verbatim evidence:*
     - Carrier and service-side vendor tracing (`(f)`): `sns-active-tracing.html`: `"Use AWS X-Ray to trace and analyze user requests as they pass through your Amazon SNS topics to Amazon Data Firehose, AWS Lambda, Amazon SQS, and HTTP/S endpoint subscriptions."`; `"If you call an Amazon SNS API from a service that's already being traced, Amazon SNS passes the trace through, even if X-Ray tracing isn't enabled on the API."`; opt-in per topic via `TracingConfig: Active` (not OTel; emits X-Ray segments).
     - Arrival date: `document-history.html` (`February 8, 2023`): `"You can now configure Amazon SNS active tracing, enabling you to trace and analyze requests as they travel through your Amazon SNS topics."`
     - Contrib OTel (`(e)`): `aws-sdk-2.2/library/README.md` lists `SNS.Publish` under experimental message-attribute propagator injection (subject to the 10-attribute limit; `SNS.PublishBatch` unsupported there).

7. **`Google Cloud Pub/Sub`** — Categories: **`(b)`** *(service-side OTel span emission `not verified`)*
   - *Primary sources (read 2026-12-11):*
     - `https://github.com/googleapis/google-cloud-go/blob/main/pubsub/pubsub.go`
     - `https://github.com/googleapis/google-cloud-go/blob/main/pubsub/trace.go`
     - `https://github.com/googleapis/google-cloud-go/blob/main/pubsub/CHANGES.md`
     - `https://github.com/googleapis/java-pubsub/blob/main/CHANGELOG.md`
   - *Verbatim evidence:*
     - Carrier (`trace.go`): `const googclientPrefix string = "googclient_"` and `"// injectPropagation injects context data into the Pub/Sub message's Attributes field."` using `propagation.TraceContext{}.Inject(ctx, newMessageCarrier(msg))`.
     - Official client OTel (`(b)`): `pubsub.go`: `"// EnableOpenTelemetryTracing enables tracing for this client. This defaults to false. ... attributes, links, and span names are EXPERIMENTAL"`.
     - Arrival dates: `google-cloud-go` `pubsub/CHANGES.md`: `1.42.0 (2024-08-19)` `"pubsub: Add opentelemetry tracing support (#10709)"`; `java-pubsub` `CHANGELOG.md`: `1.133.0 (2024-10-01)` `"Add OpenTelemetry tracing to the Publisher and Subscriber (#2086)"`.
     - Unverified: `docs.cloud.google.com` blocked automated browse, so managed Pub/Sub service-side span emission is `not verified` (the official client repositories read document client-side spans only).

8. **`Azure Service Bus`** — Categories: **`(b) + (f)`**
   - *Primary sources (read 2026-12-11):*
     - `https://github.com/Azure/azure-sdk-for-net/blob/main/sdk/core/Azure.Core/samples/Diagnostics.md`
     - `https://github.com/Azure/azure-sdk-for-net/blob/main/sdk/core/Azure.Core/src/Shared/MessagingClientDiagnostics.cs`
     - `https://github.com/Azure/azure-sdk-for-net/blob/main/sdk/servicebus/Azure.Messaging.ServiceBus/CHANGELOG.md`
     - `https://github.com/Azure/azure-sdk-for-net/blob/main/sdk/core/Azure.Core/CHANGELOG.md`
   - *Verbatim evidence:*
     - Carrier (`MessagingClientDiagnostics.cs`): AMQP `ApplicationProperties` — constants `TraceParent = "traceparent"`, `TraceState = "tracestate"`, and `DiagnosticIdAttribute = "Diagnostic-Id"`; `TryExtractTraceContext` checks `traceparent`/`tracestate` when `ActivityExtensions.SupportsActivitySource` is enabled and falls back to `Diagnostic-Id`.
     - Official SDK OTel (`(b)`) vs default `DiagnosticListener` (`(f)`): `Diagnostics.md`: `"Most of Azure client libraries released in or after November 2023 have OpenTelemetry support enabled by default. Tracing support in messaging libraries (Azure.Messaging.ServiceBus and Azure.Messaging.EventHubs) remains experimental."` Enabled opt-in via `AppContext.SetSwitch("Azure.Experimental.EnableActivitySource", true)` (or env var).
     - Arrival dates: `Azure.Messaging.ServiceBus/CHANGELOG.md`: `7.0.0-preview.3 (2020-06-08)` `"Add diagnostic tracing"` (`DiagnosticListener`); `7.13.0 (2023-03-08)` `"ActivitySource activities that are used when using the experimental OpenTelemetry support will include the az.schema_url tag"`; `7.17.0 (2023-11-14)` `"Updated tracing attributes names to conform to OpenTelemetry semantic conventions version 1.23.0."` Service-side OTel span emission was `not found` on the pages read.

9. **`Redis Streams`** — Categories: **`(b) + (e)`** *(command-level DB spans only; zero built-in stream-entry trace propagation)*
   - *Primary sources (read 2026-12-11):*
     - `https://redis.io/docs/latest/develop/data-types/streams/`
     - `https://redis.io/docs/latest/develop/clients/observability/`
     - `https://github.com/redis/go-redis/blob/master/extra/redisotel/tracing.go` (`extra/redisotel/v9.0.0` tagged `2023-01-30`)
     - `https://github.com/open-telemetry/opentelemetry-python-contrib/blob/main/instrumentation/opentelemetry-instrumentation-redis/README.rst`
   - *Verbatim evidence:*
     - Carrier: Redis Stream entries are flat field-value pairs (`XADD` creates `"new entries with field-value pairs"`, with no separate header section).
     - Server and official clients: `redis/redis` has `0` `opentelemetry`/`traceparent` matches. `redis.io/docs/latest/develop/clients/observability/` documents official OTel **metrics** only (`"Some Redis client libraries implement the OpenTelemetry (OTel) observability framework to let you gather performance metrics for your application. ... Currently, the following clients support OTel: redis-py, go-redis, node-redis."`). Official `redis/go-redis` module `extra/redisotel/tracing.go` (`extra/redisotel/v9.0.0`, `2023-01-30`) provides opt-in `InstrumentTracing` emitting `SpanKindClient` DB spans (`(b)`), with `0` references to `traceparent`, propagation, or stream entries. Separate contrib `opentelemetry-instrumentation-redis` (`(e)`) likewise traces Redis commands without stream-entry propagation.

10. **`BullMQ`** (including BullMQ Pro) — Categories: **`(b)`**
    - *Primary sources (read 2026-12-11):*
      - `https://docs.bullmq.io/guide/telemetry/traces`
      - `https://docs.bullmq.io/bullmq-pro/telemetry`
      - `https://github.com/taskforcesh/bullmq/blob/master/src/interfaces/telemetry.ts`
      - `https://github.com/taskforcesh/bullmq/releases/tag/v5.22.0` (published `2024-10-31`)
      - `https://github.com/taskforcesh/bullmq-otel/releases` (`v1.0.0` published `2024-11-01`)
    - *Verbatim evidence:*
      - Carrier: stored in job options under `opts.telemetry.metadata` (`src/classes/queue.ts`, `src/classes/worker.ts`, and `guide/telemetry/traces`: `"Producer side: When adding a job, the trace context is captured and stored with the job data; Consumer side: When processing a job, the trace context is extracted and used to continue the trace"`, with per-job `telemetry: { omitContext: true }` or `{ metadata: customContextData }`).
      - Official client OTel (`(b)`): `telemetry.ts`: `"This interface allows third-party libraries to integrate their own telemetry system. The interface is heavily inspired by OpenTelemetry but it's not limited to it."` Opt-in via passing `telemetry: new BullMQOtel(...)` to `Queue`, `Worker`, or `FlowProducer`, emitting `PRODUCER`, `CONSUMER`, and `INTERNAL` spans.
      - Arrival dates: `bullmq` `v5.22.0` (`2024-10-31`) `"feat(queue): add a telemetry interface (#2721)"`; `bullmq-otel` `v1.0.0` (`2024-11-01`).
      - BullMQ Pro (`bullmq-pro/telemetry`, last updated `2024-12-10`): `"In the same fashion we support telemetry in BullMQ open source edition, we also support telemetry for BullMQ Pro. It works basically the same, in fact you can just the same integrations available for BullMQ in the Pro version."` (`QueuePro` and `WorkerPro` take `telemetry: new BullMQOtel(...)`, supporting Pro groups and batching).

11. **`Celery`** — Categories: **`(a) + (e)`**
    - *Primary sources (read 2026-12-11):*
      - `https://github.com/celery/celery/blob/main/docs/internals/protocol.rst`
      - `https://github.com/celery/celery` (code search: `0` matches for `opentelemetry` or `traceparent`)
      - `https://github.com/open-telemetry/opentelemetry-python-contrib/blob/main/instrumentation/opentelemetry-instrumentation-celery/src/opentelemetry/instrumentation/celery/__init__.py`
    - *Verbatim evidence:*
      - Carrier (`protocol.rst`, Message Protocol Version 2): `"Meta-data moved to headers."` and `"root_id and parent_id fields helps keep track of work-flows."`
      - Core and contrib OTel (`(a) + (e)`): `celery/celery` core emits no distributed tracing spans; `opentelemetry-instrumentation-celery` hooks `signals.before_task_publish` (`inject(headers)` with `SpanKind.PRODUCER`) and `signals.task_prerun` (`extract(request, getter=celery_getter)` with `SpanKind.CONSUMER`), noting `"use_span_links (bool): When True, Celery task execution spans will be linked to the task creation spans instead of being created as child spans. ... Defaults to False to maintain backward compatibility."`

12. **`Sidekiq`** (including Sidekiq Pro and Sidekiq Enterprise) — Categories: **`(a) + (e)`**
    - *Primary sources (read 2026-12-11):*
      - `https://github.com/sidekiq/sidekiq/wiki/middleware`
      - `https://github.com/sidekiq/sidekiq/wiki/Pro-Metrics`
      - `https://github.com/sidekiq/sidekiq/blob/main/Pro-Changes.md` and `https://github.com/sidekiq/sidekiq/blob/main/Ent-Changes.md`
      - `https://github.com/open-telemetry/opentelemetry-ruby-contrib/blob/main/instrumentation/sidekiq/lib/opentelemetry/instrumentation/sidekiq/middlewares/client/tracer_middleware.rb`
      - `https://github.com/open-telemetry/opentelemetry-ruby-contrib/blob/main/instrumentation/sidekiq/lib/opentelemetry/instrumentation/sidekiq/middlewares/server/tracer_middleware.rb`
    - *Verbatim evidence:*
      - Carrier (`wiki/middleware`): `"You can use client middleware to add job metadata to the job before pushing it to Redis. The same job data will be available to the server middleware before the job is executed"`; `"Sidekiq 5+ ships with no middleware out of the box."`
      - Core and Pro/Enterprise (`(a)`): `sidekiq/sidekiq` has `0` `opentelemetry`/`traceparent` matches. `Pro-Metrics`, `Pro-Changes.md` and `Ent-Changes.md` document StatsD/DogStatsD runtime metrics (`"Sidekiq Pro can send runtime metrics to Statsd for distribution"`) and Enterprise historical metrics; no built-in distributed tracing was found in OSS, Pro or Enterprise.
      - Contrib OTel (`(e)`): `opentelemetry-instrumentation-sidekiq` calls `OpenTelemetry.propagation.inject(job)` in client middleware (`kind: :producer`) and `OpenTelemetry.propagation.extract(msg)` in server middleware (`kind: :consumer`, configurable `:link`, `:child`, or `:none` propagation style).

13. **`Temporal`** — Categories: **`(b) + (d) + (f)`**
    - *Primary sources (read 2026-12-11):*
      - `https://github.com/temporalio/temporal/blob/main/docs/development/tracing.md`
      - `https://github.com/temporalio/temporal/blob/main/common/telemetry/config.go`
      - `https://github.com/temporalio/temporal/releases/tag/v1.18.0` (published `2022-09-19`, includes commit `f86b8d2c` from `2022-06-22`)
      - `https://docs.temporal.io/encyclopedia/context-propagation`
      - `https://docs.temporal.io/develop/go/platform/observability`
      - `https://docs.temporal.io/develop/go/integrations/opentelemetry-v2`
      - `https://github.com/temporalio/sdk-go/blob/master/contrib/opentelemetry/tracing_interceptor.go`
      - `https://github.com/temporalio/sdk-go/releases/tag/v1.12.0` (published `2021-12-08`)
    - *Verbatim evidence:*
      - Carrier (`opentelemetry-v2` and `tracing_interceptor.go`): `"Propagated values are stored in the Temporal header under _tracer-data."`; `DefaultTextMapPropagator` combines W3C `TraceContext` and `Baggage`; warns `"Do not put credentials, tokens, or personal data in baggage since the plugin serializes it into Temporal headers that can be persisted in Workflow Event History."`
      - Server-side OTel (`(d)`): `docs/development/tracing.md`: `"The Temporal server supports ability to configure OTEL trace exporters to support emitting spans and traces for observability. More specifically, the server uses the Go Open Telemetry library ... No trace exporters are configured by default and thus trace data is neither collected nor emitted without additional configuration."` Commit `f86b8d2c` (PR `#2896`, `2022-06-22`) shipped in Temporal Server `v1.18.0` (`2022-09-19`).
      - Official SDKs (`(b) + (f)`): `sdk-go` `v1.12.0` (`2021-12-08`): `"tracing is now implemented for both OpenTracing and OpenTelemetry via"` interceptors (`contrib/opentelemetry`, opt-in; plus Go OpenTelemetry v2 pre-release replay-safe plugin, and official Go Datadog/OpenTracing interceptors counted under `(f)`).

14. **`River`** (including River Pro) — Categories: **`(b)`**
    - *Primary sources (read 2026-12-11):*
      - `https://riverqueue.com/docs/open-telemetry`
      - `https://riverqueue.com/docs/metrics`
      - `https://riverqueue.com/docs/pro/changelog`
      - `https://github.com/riverqueue/river/blob/master/rivertype/river_type.go`
      - `https://github.com/riverqueue/rivercontrib/blob/master/otelriver/middleware.go`
      - `https://github.com/riverqueue/rivercontrib/blob/master/CHANGELOG.md`
    - *Verbatim evidence:*
      - Carrier (`river_type.go` and `otelriver/middleware.go`): `JobRow.Metadata []byte` (`"Metadata is a field for storing arbitrary metadata on a job"`). `middleware.go`: `"EnableTracePropagation injects W3C trace context (traceparent/tracestate) into job metadata on insert and extracts it on work, adding a span link from the work span back to the span that enqueued the job."` Uses `trace.WithLinks(trace.Link{SpanContext: sc})` on `SpanKindConsumer` (comment: `"We use a *link* to the span that enqueued this value, because river jobs are async by nature"`).
      - Official companion plugin (`(b)`): `docs/metrics`: `"River core has no OpenTelemetry dependency."` `docs/open-telemetry`: `"River's Go OpenTelemetry plugin is distributed as otelriver in the rivercontrib repository."` Opt-in via `Plugins: []rivertype.Plugin{otelriver.NewMiddleware(...)}`; non-Go languages (Java, Ruby, Rust, TypeScript) use custom middleware/plugins.
      - Arrival dates (`rivercontrib/CHANGELOG.md`): `v0.1.0` (`2025-03-16`, tagged `2025-03-17`) introduced `otelriver`; `v0.8.0` (`2026-05-15`) added handling for River Pro batch job errors; `v0.11.0` (`2026-07-02`) added `EnableTracePropagation` (`false` by default).
      - River Pro (`docs/pro/changelog`): no separate Pro tracing system found beyond `otelriver` and its Pro batch error handling.

15. **`Oban`** (including Oban Pro) — Categories: **`(a) + (e)`**
    - *Primary sources (read 2026-12-11):*
      - `https://hexdocs.pm/oban/Oban.Telemetry.html`
      - `https://github.com/oban-bg/oban/blob/main/lib/oban/job.ex`
      - `https://github.com/oban-bg/oban/blob/main/lib/oban/telemetry.ex` (`v0.4.0` commit `57ac4be7`, `2019-06-10`)
      - `https://oban.pro/pro` and `https://oban.pro/docs/pro/overview.html`
      - `https://github.com/open-telemetry/opentelemetry-erlang-contrib/blob/main/instrumentation/opentelemetry_oban/README.md`
      - `https://github.com/open-telemetry/opentelemetry-erlang-contrib/blob/main/instrumentation/opentelemetry_oban/lib/opentelemetry_oban.ex`
      - `https://github.com/open-telemetry/opentelemetry-erlang-contrib/blob/main/instrumentation/opentelemetry_oban/lib/opentelemetry_oban/job_handler.ex`
    - *Verbatim evidence:*
      - Carrier (`job.ex`): `field :meta, :map, default: %{}` (`":meta — a map containing additional information about the job"`).
      - Core and Oban Pro (`(a)`): `oban-bg/oban` has `0` `opentelemetry` matches. `Oban.Telemetry` (since `v0.4.0`, `2019-06-10`) provides `"Telemetry integration for event metrics, logging and error reporting"` via Erlang `:telemetry` lifecycle events (`[:oban, :job, :start | :stop | :exception]`, engine, notifier, plugin, peer, queue, stager) rather than distributed trace spans. `oban.pro/pro` and `oban.pro/docs/pro/overview.html` list Telemetry instrumentation as OSS and add Pro worker hooks (`after_process/3`), workflows, batches, chains and chunks, with no built-in distributed trace span emitter found.
      - Contrib OTel (`(e)`): `opentelemetry_oban` wraps job insertion (`OpentelemetryOban.insert/2`, calling `:otel_propagator_text_map.inject()` into `changeset` `:meta` inside a `:producer` span) and attaches `:telemetry` handlers (`job_handler.ex`) that extract from `job.meta` (`:otel_propagator_text_map.extract_to`) and emit `:consumer` spans with configurable `:child`, `:link`, or `:none` span relationship.

#### Question 3 cohort tally (observed on 2026-12-11, denominator = 15 queue/broker rows)

- **(a) Carrier only (no official span emission of any kind):** `4 / 15` (`Apache Kafka`, `Celery`, `Sidekiq`, `Oban`).
- **(b) Official client OTel spans / OTel API, opt-in:** `8 / 15` (`RabbitMQ (AMQP 0-9-1)`, `NATS JetStream`, `Google Cloud Pub/Sub`, `Azure Service Bus`, `Redis Streams` [command-level DB spans only in `go-redis/extra/redisotel`; zero stream-entry trace propagation], `BullMQ`, `Temporal`, `River`; `7 / 15` if counting only official clients with messaging context propagation).
- **(c) Official client OTel spans / OTel API, on by default:** `0 / 15`.
- **(d) Broker or server itself emits OTel spans / uses OTel API:** `1 / 15` (`Temporal` Server, opt-in via `otel` YAML stanza, off by default; `Google Cloud Pub/Sub` managed service-side OTel span emission `not verified`).
- **(e) Separate contrib or community OTel integration:** `9 / 15` (`Apache Kafka`, `RabbitMQ (AMQP 0-9-1)`, `NATS JetStream`, `AWS SQS`, `AWS SNS`, `Redis Streams`, `Celery`, `Sidekiq`, `Oban`; `RabbitMQ (AMQP 1.0)` `(e)` `not verified`).
- **(f) Native or vendor tracing that is not OpenTelemetry:** `7 / 15` (`RabbitMQ (AMQP 0-9-1)`, `RabbitMQ (AMQP 1.0)`, `NATS JetStream`, `AWS SQS`, `AWS SNS`, `Azure Service Bus`, `Temporal`).
- **Dated changelog/release-note changes (2021–2026):** `Temporal` `sdk-go` `v1.12.0` (`2021-12-08`) and Server `v1.18.0` (`2022-09-19`); `AWS SQS` linked X-Ray traces (`2022-11-20`) and `AWS SNS` active tracing (`2023-02-08`), followed by X-Ray W3C trace ID support (`2023-10-25`), OTLP endpoint (`2024-11-21`), and X-Ray SDK/Daemon maintenance mode (`2026-02-25`, end-of-support `2027-02-25`, recommending OTel); `redis/go-redis` `extra/redisotel/v9.0.0` (`2023-01-30`); `Azure.Messaging.ServiceBus` `7.13.0` (`2023-03-08`) and `7.17.0` (`2023-11-14`); `rabbitmq-java-client` `v5.19.0` (`2023-09-27`), `rabbitmq-amqp-java-client` `v0.1.0` (`2024-09-23`), and `rabbitmq-dotnet-client` `v7.0.0` (`2024-11-06`); `Google Cloud Pub/Sub` Go `v1.42.0` (`2024-08-19`) and Java `v1.133.0` (`2024-10-01`); `BullMQ` `v5.22.0` (`2024-10-31`) and `bullmq-otel` `v1.0.0` (`2024-11-01`); `rivercontrib/otelriver` `v0.1.0` (`2025-03-16`) and `v0.11.0` (`2026-07-02`); `nats-server` `v2.11.0` (`2025-03-19`), `v2.14.0` (`2026-04-30`), and `nats.net` `v3.0.0` (`2026-07-10`).

### Steps 5–6 — Prior-art section and recommendation page (2026-12-11, ready for T69-1)

- **Step 5 (`docs/explanation/prior-art.md`):** added `## Evidence for distributed tracing across queues and brokers` with the six confirmed standards (unclassified `(a)`–`(f)`), the fifteen confirmed split queue/broker rows including Pro/Enterprise editions (`11` `One reader, source read` where source code files are cited, `4` `One reader`), the Question 3 cohort table (`denominator = 15`, observed on `2026-12-11`) and dated `2021–2026` timeline, and `78` whole-page `https://` citations (`0` `#fragment` links). Reconciled the introduction, `What this page does not establish` (including all unverified points from `2026-12-11`) and `Related pages`. No earlier reading was regraded or reworded, and no conflict with an earlier row was found.
- **Step 6 (`docs/explanation/distributed-tracing.md`, `docs/manifest.yml`, `docs/README.md`):** created the inward-only handbook page (`canonical_for: ["distributed_tracing"]`, `58` registered pages and `59` canonical topics; zero URI-scheme links and zero bare `http:`, `https:` or `mailto:` text; `docs/reference/documentation-contract.md` untouched) covering current state, Question 1 best-practice synthesis, Stop 1 attachment point (per-version vs record-slot only; pocket-level excluded per maintainer clarification) and shed retention (retain vs drop with `T39`'s read-only ruling and Codex Astra's `NeverRefusedForCapacity` point), Options A–D plus research-found Option E, the clearly labelled executor's recommendation (Option C, never a ruling), Question 4's six worked cases (naming origin, processing attempt, and HTTP/settle spans separately, including Case 6's `crates/pachinko/src/actor.rs` active-lease caveat), Question 5's mixed-context `POST /records` batch and pull reply with SDK `LinkCountLimit` (`128`) truncation policy, Question 6's D1 vs D2 comparison under decisions `0003`, `0008` and `0019`, and Question 7's eight wire, validation, memory, sampling and baggage points.
- **MANAGER TO RUN (before Step 8 / Stop 2):**
  - `just check-docs`
  - `just check`
  - Checkpoint `T69-1` adversarial reviews (`conformance` and `breakage` lenses, with `breakage` re-fetching new/changed citations only and never regrading earlier rows) via Codex Sol (`gpt-6.2-sol`) and Codex Astra (`gpt-6-astra`, per the 2026-12-11 maintainer review delta).
- **Correction from T69-1 (2026-12-11):** Context ("Rules that hand out records") and
  step 6's Question 4 item 6 say a skipped pull leaves the lease read at `204`. That holds
  only when the skipped pull would have claimed a new lease. When the consumer already held
  an active lease, the owner skips the pull and the lease read answers `200` with the
  existing held set (`crates/pachinko/src/actor.rs`,
  `crates/pachinko/src/http/lease_read.rs`). `docs/explanation/distributed-tracing.md`
  Case 6 states both.
- **Correction from T69-1 (2026-12-11):** the "Question 3 cohort tally" above is
  superseded by `docs/explanation/prior-art.md` after T69-1: the official-client
  messaging-propagation subtotal is `6 / 15` (NATS `.NET` propagation not verified), and
  category `(d)` is `1 / 15` found (Temporal), with Google Cloud Pub/Sub's managed
  service `not verified` and Azure Service Bus's `not found`. The new section now carries
  `79` whole-page citations (`77` distinct) after adding Sidekiq's `Ent-Changes.md`.

### Checkpoint T69-1 adversarial review (round 1, 2026-12-11, at `1b7bc29`)

- **Harness, models and triage:** four read-only reviews over `1b7bc29` by **Codex Sol**
  (`gpt-6.2-sol`) and **Codex Astra** (`gpt-6-astra`), running both `conformance` and
  `breakage` lenses each; a separate triage subagent verified every finding against the
  tree and primary sources (`ai_tmp/review/T69-1/verdicts.md` on the manager machine).
- **Merged verdicts:** `44` merged findings — `43` valid, `1` invalid (`V40`:
  `just check-docs` is a manager-run action in this cloud-builder workflow, not a builder
  defect).
- **Valid HIGH findings (6):** `V01`, `V02`, `V03`, `V04`, `V37` and `V43`. Under
  `tickets/CONVENTIONS.md` §14, one more review round (`T69-1` round 2) runs over the fix
  diff.
- **Breakage URL re-fetches and row grades:** both breakage reviewers reached the network
  and re-fetched all cited URLs. No row in `docs/explanation/prior-art.md` was regraded by
  the builder; a `second reader` grade comes only after round 2 if a reviewer explicitly
  upholds a row.
- **Maintainer approval of plan-text edits (`2026-12-11`, question dialog):** for items
  `25`, `28` and `29` (which edit approved plan text beyond `status:` and hand-back notes),
  the maintainer answered `"Allow all three (Recommended)"`.
- **T69-1 plan delta (2026-12-11):** Verification, Acceptance criteria, Goal, Non-goals
  and Step 13 updated per item `25` (`V37`, `V41`–`V45`): per-commit protected-path check
  comparing merge commits against their `origin/quint-spec` parent (using `ancestor_rc`
  and `diff_rc` to keep `typos` clean), column-exact standards and systems row guards,
  expanded inward-only URI-scheme guard, spike fork-ancestry assertions and `spike_pushed=no`
  message, conditional deliverable path-pattern and diff-presence guards, and `just check`
  final-line check.
- **T69-1 plan delta (2026-12-11):** Stop 4 offers only per-version and record-slot
  attachment and retain-vs-drop shed retention (retain primary), per Stop 1.
- **T69-1 plan delta (2026-12-11):** the spike's supersede or redelivery assertion is as
  step 9 now states (supersede: distinct origins; redelivery: one origin, distinct
  processing spans).
- **Applied fixes:** all `43` valid findings applied across
  `docs/explanation/distributed-tracing.md` (items `1`–`24` and `26`),
  `docs/explanation/prior-art.md` (items `30`–`34`, keeping every Category and Grade cell
  unchanged), and `tickets/T69-distributed-tracing-research.md` (items `25`, `27`–`29`),
  keeping Stop 1 answers untouched.
- **MANAGER TO RUN (for `T69-1` round 2):**
  - `just check-docs`
  - `just check`
  - `T69-1` round 2 adversarial review over the fix diff.

### Checkpoint T69-1 adversarial review (round 2, 2026-12-11, at `0b1af74`)

- **Gate at `0b1af74` (2026-12-11, manager-run locally):** `just check-docs` exited `0`,
  and `just check` exited `0`, ending `All checks passed and the worktree is unchanged.`
- **Harness, models and triage:** four read-only reviews over `0b1af74` by **Codex Sol**
  (`gpt-6.2-sol`) and **Codex Astra** (`gpt-6-astra`), both lenses (`conformance` and
  `breakage`) each; triage by the same separate subagent
  (`ai_tmp/review/T69-1/verdicts-2.md` on the manager machine). This was the final
  `tickets/CONVENTIONS.md` §14 round for `T69-1`.
- **Merged verdicts:** `37` reviewer IDs merged to `27` findings — all `27` valid
  (`R2V23` and `R2V25` partly valid), including `1` HIGH finding (`R2V01`).
- **Maintainer approval of round-2 plan-text edits (2026-12-11, question dialog):** for
  items `1`–`7`, the maintainer answered `"Allow items 1–7 (Recommended)"`.
- **T69-1 round-2 plan delta (2026-12-11, item 1 — `V03` residual):** updated Context
  ("Rules that hand out records") and Step 6 Question 4 item 6 so skipped pulls distinguish
  `204` (new-lease claim skipped) from `200` with existing held set (pull skipped under an
  already-active lease).
- **T69-1 round-2 plan delta (2026-12-11, item 2 — `V36` residual):** aligned Goal and
  Acceptance spike criteria wording with Step 9 (supersede with distinct publish origins,
  or redelivery with one unchanged origin and two linked processing spans).
- **T69-1 round-2 plan delta (2026-12-11, item 3 — `R2V10`):** updated Step 11 questions 1
  and 2 to include Option E (variants `E1` and `E2`) alongside Options A–D.
- **T69-1 round-2 plan delta (2026-12-11, item 4 — `R2V02` / `V37` residual):** updated
  Verification protected-history check to fail closed via an in-memory `protected_hits`
  counter and `protected_report` helper with `report_rc` check.
- **T69-1 round-2 plan delta (2026-12-11, item 5 — `R2V04` / `V41` residual):** tightened
  Verification standards and systems `awk` row guards to handle escaped pipes, enforce
  non-empty columns and full `](https://...)` URLs, and forbid `(a)` combined with
  `(b)`/`(c)`/`(d)`/`(f)`.
- **T69-1 round-2 plan delta (2026-12-11, item 6 — `R2V05` / `V42` residual):** expanded
  Verification inward-only `scheme_hits` regex to catch protocol-relative `//`, HTML
  entities in destinations, and multi-line reference link definitions.
- **T69-1 round-2 plan delta (2026-12-11, item 7 — `R2V06` / `V44` residual):** tightened
  Verification conditional path patterns to reject nested subdirectories and tightened the
  `tickets/README.md` row guard to require exact file-cell match and `count == 1`.
- **Applied fixes:** applied items `1`–`25` across
  `tickets/T69-distributed-tracing-research.md` (items `1`–`8`),
  `docs/explanation/distributed-tracing.md` (items `9`–`17`), and
  `docs/explanation/prior-art.md` (items `18`–`25`), keeping Stop 1 answers and all
  `Category` cells unchanged.
- **Second-reader grades applied (per manager ruling after round 2):** moved `Grade` to
  `Second reader` (keeping `source read` where present) **only** on the `9` rows
  explicitly upheld by both Sol and Astra breakage reviewers with no valid round-2 finding
  against them (`W3C Trace Context`, `OpenTelemetry messaging semantic conventions` and
  `CloudEvents distributed-tracing extension` as `Second reader`; `RabbitMQ (AMQP 0-9-1)`,
  `RabbitMQ (AMQP 1.0)`, `Azure Service Bus`, `Sidekiq`, `River` and `Oban` as
  `Second reader, source read`), and reconciled `docs/explanation/prior-art.md`'s
  section intro and `What this page does not establish`. The remaining `12` rows stay
  `One reader` (`5` with `source read`), including the `8` rows upheld by one reviewer but
  revised or carrying a round-2 open point (`Apache Kafka`, `NATS JetStream`, `AWS SQS`,
  `AWS SNS`, `Google Cloud Pub/Sub`, `Redis Streams`, `Celery`, `Temporal`).
- **Deferred to Open points (needing new research rather than round-2 edits):**
  - `OpenTelemetry messaging attribute inventory (T69-1 round 2)` (required and recommended
    messaging attributes not recorded; read before any Option D/E work or before Stop 4 if
    requested).
  - `NATS .NET context propagation (T69-1 round 2)` (`nats.net` `v3.0.0` guide and `v2.6.0`
    source left `not verified` in this round; citing it would move the official-client
    messaging-propagation subtotal from `6 / 15` to `7 / 15`).
- **Correction from T69-1 round 2 (2026-12-11):** the Step 4 `AWS SQS` reading quotes the
  maintenance-mode date and the end-of-support date as one `November 26, 2025` entry. The
  AWS X-Ray document history, re-read on 2026-12-11, dates the end-of-support notice
  (support ends 2027-02-25) to `November 26, 2025` and carries the maintenance-mode
  statement (2026-02-25) in a separate support-timeline entry; both pages now say so.

### Stop 2 — Outward links check (step 8, 2026-12-11)

- **Maintainer answer (2026-12-11, question dialog):** `"Yes, run it (Recommended)"` for
  running `just check-links-online` (repo-wide, with `lychee.toml`'s `cache = true` and
  `accept = [200, 204, 206, 429]` caveats noted).
- **Manager results at `58b2f27` (`2026-12-11T23:20:30Z`, manager-run locally):**
  - `just check-docs`: exit `0`.
  - `just check`: exit `0`, last line `All checks passed and the worktree is unchanged.`
  - `git status --short --untracked-files=all`: empty.
  - Authorised Stop 2 run `PATH="$HOME/.cargo/bin:$PATH" just check-links-online`: exit `0`,
    output:
    - `prek run --all-files --hook-stage manual lychee-online`
    - `Lychee online (manual)...................................................Passed`
  - **Caveat:** `just check-links-online` is repo-wide, and `lychee.toml` enables
    `cache = true` and `accept = [200, 204, 206, 429]`, so green output does not prove a
    fresh `200` read of each newly cited URL.

### Stop 3 — Spike scope (step 9, 2026-12-11)

- **Proposed contract put to the maintainer at this Stop 3 commit** (its pushed short SHA
  is `<fork sha>`, quoted in the Stop 3 chat prompt and recorded here with the Stop 3
  answers):
  - **Branch and separate push authorisation:** cut `spike/t69-trace-propagation` from
    `<fork sha>`, never merged; ask separately for push authorisation to `origin`
    (recommended: authorise push; alternative: keep local and quote output headed by local
    `<tested spike sha>`).
  - **Own worktree and `target/`:** dedicated sibling git worktree
    (`../pachinko-spike-t69`) with `CARGO_TARGET_DIR="$PWD/target"`.
  - **Path allowlist and `libpachinko` bound:** zero effect traits, zero telemetry calls
    and zero dependency changes in `libpachinko`. Recommended allowlist adds pure opaque
    `TraceContext` data in `crates/libpachinko/src/` (`ids.rs`, `lib.rs`,
    `queue/types.rs`, `records.rs`, `records/memory.rs`, `queue/pockets.rs`,
    `queue/renew.rs`) plus `crates/pachinko/` (`Cargo.toml`, `src/trace_context.rs`,
    `src/lib.rs`, `src/http.rs`, `src/http/batch.rs`, `src/http/lease_read.rs`,
    `tests/trace_propagation.rs`) and spike `Cargo.lock` (alternative: `crates/pachinko`
    only with a spike-only side table in `crates/pachinko/src/actor.rs`, zero edits in
    `crates/libpachinko/`).
  - **Candidate crates, versions and features (spike branch only):**
    `opentelemetry = { version = "0.31.0", default-features = false, features = ["trace"] }`
    and
    `opentelemetry_sdk = { version = "0.31.0", default-features = false, features = ["trace", "testing"] }`
    under `[dev-dependencies]` of `crates/pachinko/Cargo.toml` (Option C spike, zero new
    runtime dependencies in `crates/pachinko` or `crates/libpachinko`; optional D1
    service-span variant moves the same two crates into `[dependencies]` of
    `crates/pachinko/Cargo.toml` and adds `crates/pachinko/src/actor.rs` to the
    allowlist). Compatibility with `rustc 1.99.1`, `tracing 0.1.44` and `axum 0.8.9` is a
    **hypothesis until the spike build passes**; zero dependency changes on
    `ticket/t69-distributed-tracing-research`.
  - **What the spike proves:** normal HTTP (`axum` via `pachinko::serve`) and owner-task
    (`actor.rs`) path; independently scoped publisher and consumer clients (separate
    `ureq::Agent`s, separate `SdkTracerProvider`s with separate `InMemorySpanExporter`s,
    extraction strictly from pull/lease JSON via `TraceContextPropagator`, zero ambient or
    hardcoded IDs); programmatic assertions on trace IDs, parent IDs, span kinds and span
    links across publish -> pull -> ack, a supersede case with distinct publish origins
    (queued supersede and defer-behind-held), a release redelivery case with one unchanged
    publish origin and two linked processing spans, a mixed-context batch publish/pull, a
    no-context control, and W3C validation rejections; deterministic stdout summary from
    the in-memory exporters.
  - **Named commands (run after committing clean at `<tested spike sha>` with
    `git status --short --untracked-files=all` empty):**
    - `cargo test --locked -p pachinko --test trace_propagation -- --nocapture`
    - `cargo test --locked -p libpachinko --lib`
    - `cargo test --locked -p pachinko --test http --test batch_publish`
  - **Cargo network fetch, `CARGO_HOME` and nothing else outside the worktree:** explicit
    network authorisation for `cargo` to fetch crates from crates.io on the spike branch;
    `CARGO_HOME="$PWD/ai_tmp/cargo-home"` inside the spike worktree (recommended, already
    gitignored via `ai_tmp/`, writes nothing outside the worktree) vs explicit approval
    for shared `~/.cargo/registry`; nothing else outside the worktree (no collector, no
    Docker, no external tool).
  - **Sandbox vs `MANAGER TO RUN` and who builds:** builder sandbox has `rustc 1.99.1`,
    `cargo 1.99.1` and `git`, with no pre-warmed registry (`CARGO_HOME=/opt/cargo` has
    only `bin/` and `env`, no `~/.cargo/registry`) and no `just`, `prek`, `typos` or
    `codex`. Recommended: builder writes, commits clean, builds and runs the spike in the
    sandbox using worktree-local `CARGO_HOME` (falling back to `MANAGER TO RUN` locally if
    crates.io is unreachable here); `just check-docs`, `just check`,
    `prek run shell-fences` and all Codex reviews remain `MANAGER TO RUN`.
  - **Optional extra review (`T69-1b`):** `T69-2` already covers
    `<fork sha>..<tested spike sha>` at close; any review checkpoint runs Codex Astra
    (`gpt-6-astra`) beside Codex Sol (`gpt-6.2-sol`), both lenses each, per the
    maintainer's 2026-12-11 instruction (`MANAGER TO RUN`). Recommended: no extra
    `T69-1b` checkpoint.
- **Gate at `b750c55` (2026-12-11, manager-run locally):** `just check-docs` exit `0`;
  `just check` exit `0`, last line `All checks passed and the worktree is unchanged.`;
  `git status --short --untracked-files=all` empty.
- **Maintainer answers (2026-12-11, question dialog; `<fork sha>` = `b750c55`):**
  1. **Spike shape:** `"Option C, 15 paths (Recommended)"` — the 15-path allowlist exactly
     as listed; pure opaque `TraceContext` data in `libpachinko`, no effect trait, no
     telemetry call, no change to `crates/libpachinko/Cargo.toml` or root `Cargo.toml`.
  2. **Proof and crates:** `"Approve as proposed (Recommended)"` — all six asserted
     scenarios, deterministic `InMemorySpanExporter`, `opentelemetry 0.31.0` (`trace`) and
     `opentelemetry_sdk 0.31.0` (`trace`, `testing`) as dev-dependencies of
     `crates/pachinko` on the spike branch only; if they do not resolve or build, stop and
     report, never swap.
  3. **Logistics:** `"Approve (a), (b) and (c) (Recommended)"` — `cargo` may fetch from
     crates.io into `CARGO_HOME="$PWD/ai_tmp/cargo-home"` inside the spike worktree
     (network authorised by Stop 3 for that alone); builder writes, commits, confirms
     `git status --short --untracked-files=all` is empty, then builds and runs the three
     named `--locked` commands at that clean `<tested spike sha>`, then pushes
     `spike/t69-trace-propagation` to `origin` (no force-push, never merged). If crates.io
     is unreachable, push the code and mark the commands `MANAGER TO RUN`.
  4. **Review:** `"Yes, review before Stop 4 (Recommended)"` — checkpoint `T69-1b` (Codex
     Sol and Codex Astra, both lenses, `MANAGER TO RUN`) over
     `<fork sha>..<tested spike sha>` after the tests pass; `T69-2` still runs at close.

### Step 10 — Option C propagation spike (`spike/t69-trace-propagation`, 2026-12-11)

- **Fork commit (`<fork sha>`):** `b750c55` (ticket branch commit approved at Stop 3).
- **Earlier tested spike commit (history, reviewed at `T69-1b`):** `adf4670`
  (`adf467009fe18c58e84822478acb07619cb423c5`).
  - **Gate at `142ea32` (2026-12-11, manager-run locally):** `just check-docs` exit `0`;
    `just check` exit `0`, last line `All checks passed and the worktree is unchanged.`
  - **Manager local reproduction of `adf4670` (`2026-12-11T23:57:15Z`, fresh worktree,
    `CARGO_HOME` inside it):** `git status --short --untracked-files=all` clean before
    and after; Command 1 exit `0` (`1 passed`), Command 2 exit `0` (`37 passed`),
    Command 3 exit `0` (`15 passed` and `29 passed`).
- **Clean tested spike commit (`<tested spike sha>`, after `T69-1b` fixes `S1`–`S9`):**
  `46b28f1` (`46b28f1a0420888a6dcb4c06c725b4b7120fc622`), committed fast-forward over
  `adf4670` in the dedicated sibling worktree (`../pachinko-spike-t69`) with
  `CARGO_HOME="$PWD/ai_tmp/cargo-home"` and `CARGO_TARGET_DIR="$PWD/target"`.
  `git status --short --untracked-files=all` was empty in the spike worktree before and
  after running all commands at `46b28f1`.
- **Push status and non-merge guards:** pushing `spike/t69-trace-propagation` was
  authorised at Stop 3 Q3 (`"Approve (a), (b) and (c) (Recommended)"`). Pushed
  fast-forward to `origin` (`adf4670..46b28f1`) with no force-push and never merged:
  - `git ls-remote origin refs/heads/spike/t69-trace-propagation`:
    `46b28f1a0420888a6dcb4c06c725b4b7120fc622 refs/heads/spike/t69-trace-propagation`
  - `git rev-list b750c55..46b28f1`: 2 commits
    (`46b28f1a0420888a6dcb4c06c725b4b7120fc622`,
    `adf467009fe18c58e84822478acb07619cb423c5`).
  - For every commit `c` in `b750c55..46b28f1`:
    - `git merge-base --is-ancestor "$c" origin/quint-spec`: exit `1` (both commits).
    - `git merge-base --is-ancestor "$c" ticket/t69-distributed-tracing-research`: exit `1`
      (both commits).
- **15-path allowlist and `libpachinko` purity verified (`git diff --no-renames --name-only b750c55..46b28f1`):**
  exact 15 paths (`Cargo.lock`, `crates/libpachinko/src/ids.rs`,
  `crates/libpachinko/src/lib.rs`, `crates/libpachinko/src/queue/pockets.rs`,
  `crates/libpachinko/src/queue/renew.rs`, `crates/libpachinko/src/queue/types.rs`,
  `crates/libpachinko/src/records.rs`, `crates/libpachinko/src/records/memory.rs`,
  `crates/pachinko/Cargo.toml`, `crates/pachinko/src/http.rs`,
  `crates/pachinko/src/http/batch.rs`, `crates/pachinko/src/http/lease_read.rs`,
  `crates/pachinko/src/lib.rs`, `crates/pachinko/src/trace_context.rs`,
  `crates/pachinko/tests/trace_propagation.rs`). The `T69-1b` fix commit `46b28f1`
  touched only `crates/pachinko/src/trace_context.rs` and
  `crates/pachinko/tests/trace_propagation.rs` (`Cargo.lock` unchanged). Zero changes to
  `Cargo.toml`, `crates/libpachinko/Cargo.toml`, or any file on
  `ticket/t69-distributed-tracing-research`; zero new traits and zero telemetry imports or
  calls in `crates/libpachinko/src/`.
- **Exact crates and features added on `spike/t69-trace-propagation` only** (under
  `[dev-dependencies]` of `crates/pachinko/Cargo.toml`; zero new runtime dependencies in
  either crate):
  - `opentelemetry = { version = "0.31.0", default-features = false, features = ["trace"] }`
  - `opentelemetry_sdk = { version = "0.31.0", default-features = false, features = ["trace", "testing"] }`
  - Lockfile delta (`Cargo.lock`, updated per `H1` / `K19`): 24 packages added
    (`opentelemetry 0.31.0`, `opentelemetry_sdk 0.31.0`, `getrandom 0.3.4`,
    `rand 0.9.5`, `rand_chacha 0.9.0`, `rand_core 0.9.5`, `futures-channel`,
    `futures-executor`, `futures-macro`, `futures-sink`, `tokio-stream`, `bumpalo`,
    `ppv-lite86`, `r-efi`, `rustversion`, `wasip2`, `wasm-bindgen*`, `js-sys`,
    `wit-bindgen`, `zerocopy*`); no existing package's version changed, but existing
    entries' dependency lists did (`futures-util` gains `futures-macro` and
    `futures-sink`; references to `getrandom`, `rand`, `rand_core` and `r-efi` gained
    version qualifiers).
- **Lessons learned (for Stop 4):**
  1. **Crate compatibility (`rustc 1.99.1`, `tracing 0.1.44`, `axum 0.8.9`):**
     `opentelemetry 0.31.0` and `opentelemetry_sdk 0.31.0` resolved and compiled cleanly
     under `rustc 1.99.1` with zero errors (extra `cargo clippy` and `cargo fmt --check`
     outputs at `46b28f1` are quoted below; neither is one of Stop 3's three named
     commands, per `H2` / `K18`). Notably, `opentelemetry_sdk 0.31.0` pulled in
     `getrandom 0.3.4` beside the workspace's `getrandom 0.4.3` (cargo also noted
     `0.33.1` is available); if Option D or E later adds an OpenTelemetry runtime
     dependency, `cargo-deny`'s `bans.multiple-versions` would need to be checked against
     that duplicate `getrandom` tree. Under Option C, the service adds **zero**
     OpenTelemetry runtime dependencies.
  2. **Owner-task channel crossing (`crates/pachinko/src/actor.rs`):** under Option C with
     pure opaque `TraceContext` data in `libpachinko`, `crates/pachinko/src/actor.rs`
     needed **zero edits** — `Command::Publish`, `Command::PublishBatch`,
     `PullOutcome::Batch` and `LeaseView` carried `Option<TraceContext>` across the
     `tokio::sync::mpsc` channel inside `Publication`, `HeldRecord` and `MarkedRecord`
     with no extra channel fields or task-local context propagation.
  3. **`libpachinko` outcome/data seam friction:** storing `held_trace_context` beside
     `trace_context` on private `MemoryRecords::Entry` kept `RecordStatus::Held` and
     `RecordView` untouched while isolating held version A (`O_A`) from deferred version B
     (`O_B`) across pull and `lease_view`, which the spike asserts. The `end_lease` ->
     `SupersededRecord` / `DeadLetter` hand-off also uses the held snapshot in code, but
     no spike test exercises it: scenario 2 acks A before release, no scenario nacks, and
     no read surface shows shed entries over HTTP (`H3` / `K12`). However, adding
     `trace_context` as a bare parameter to `PocketRecords` methods (`insert_queued`,
     `defer_behind_held`) and `Pockets::create` immediately hit
     `clippy::too_many_arguments` (`6/5`), because `PocketRecords` already sits at the
     5-argument threshold. A production Option C implementation in `libpachinko` will be
     cleaner if it groups `(Rank, Payload, Option<TraceContext>)` into a pure `Version`
     value struct and surfaces `held_trace_context` through `RecordStatus::Held` and
     `records/contract.rs`.
  4. **Validation and wire-format edge cases:** deriving `#[serde(deny_unknown_fields)]`
     on `TraceContextWire` rejected lone `tracestate` without `traceparent` and unknown
     fields (`baggage`) with `400 bad_request` (asserted over HTTP); duplicate JSON keys
     are refused by serde's derived `duplicate_field` check, which the spike does not
     exercise over HTTP (its sender serialises `serde_json::Value`) (`H4` / `K08`).
     Running W3C validation after `within(row, payload, limits.payload_bytes)` preserved
     exact Question 7 point 5 refusal order (`413 payload_too_large` outranks W3C-invalid
     `trace_context` in both row orders, and a failing later batch row leaves earlier
     valid rows unapplied before reaching the owner task). Future W3C versions
     (`01`..`fe`, Section 3.2.4) were refused in this fixed-55-byte version-`00` spike;
     the validator's own unit tests (`cargo test -p pachinko --lib trace_context`) are
     outside the three named commands; Stop 4 still decides between strict version `00`
     (55 bytes) and accepting future versions capped at 128 bytes. Sending an independent
     HTTP `traceparent` header confirmed that transport headers never leak into stored
     origin context.
  5. **Interoperability with the pinned SDK (`opentelemetry_sdk 0.31.0`, `H5` / `K05`):**
     its extractor rejects a version-`00` `traceparent` whose flags exceed `02` (for
     example `03` or `04`), although the spike's validator accepts any hex flags; and its
     `tracestate` parser drops the whole vendor state when a member is empty or has
     whitespace around a comma (for example `a=1,,b=2`, `a=one, b=two`), although W3C
     allows both. The spike's publisher emits only the sampled bit and canonical members,
     so its scenarios stay inside that interoperable subset. Stop 4 decides whether
     pachinko stores such values verbatim, normalises them, or refuses them.

#### Reproducible spike commands and full quoted output at `46b28f1`

The stdout summary is deterministic in scenario order and span structure; trace and span
IDs are generated at random by the SDK on each run, so the IDs differ between runs
(`H6` / `K10`).

All commands below ran at clean commit `46b28f1` (`git status --short --untracked-files=all`
empty before and after) in `../pachinko-spike-t69` with
`CARGO_HOME="$PWD/ai_tmp/cargo-home" CARGO_TARGET_DIR="$PWD/target"`:

##### Command 1 (`46b28f1`) — `cargo test --locked -p pachinko --test trace_propagation -- --nocapture` (exit `0`)

```text
   Compiling pachinko v0.1.0 (/home/antigravity/BiscuitBin/pachinko-spike-t69/crates/pachinko)
    Finished `test` profile [optimized + debuginfo] target(s) in 18.51s
     Running tests/trace_propagation.rs (target/debug/deps/trace_propagation-027b98ac5f723b21)

running 1 test

=== Scenario 1: publish -> pull -> ack ===
  [publisher] name="http.put orders/o-1@1" kind=Client trace=4688693fa0c4b486005b700dc7cfabfb span=1cbe049ff9de64e6 parent=none links=[]
  [publisher] name="publish orders/o-1@1" kind=Producer trace=c709dbb782a2125dfe2758b6faee9ba1 span=042f8b666b35ae20 parent=none links=[]
  [consumer-1] name="receive orders" kind=Client trace=fc33141f8445afc4fc6747b74e6a4e1e span=86b5441b429d71e9 parent=none links=[c709dbb782a2125dfe2758b6faee9ba1:042f8b666b35ae20[ts=pub=s1]]
  [consumer-1] name="settle.ack orders/o-1@1" kind=Client trace=e7fdcb3aec84065938a7c5262d04504a span=d6eea877d7443a91 parent=7084d75db78391f5 links=[c709dbb782a2125dfe2758b6faee9ba1:042f8b666b35ae20[ts=pub=s1]]
  [consumer-1] name="process orders/o-1@1" kind=Consumer trace=e7fdcb3aec84065938a7c5262d04504a span=7084d75db78391f5 parent=none links=[c709dbb782a2125dfe2758b6faee9ba1:042f8b666b35ae20[ts=pub=s1]]
  ASSERT OK: publish origin c709dbb782a2125dfe2758b6faee9ba1:042f8b666b35ae20 linked across receive/process/settle; settle parent = process 7084d75db78391f5

=== Scenario 2: supersede (queued) and defer-behind-held (distinct publish origins) ===
  [publisher] name="http.put p-queued/k-q@1" kind=Client trace=a16d6c650070fc0c2649ff2b2f77756f span=dd66613323facbe6 parent=none links=[]
  [publisher] name="publish p-queued/k-q@1" kind=Producer trace=af9d6261868d17b41a60222a33b4c79b span=867eb033ff72fd7a parent=none links=[]
  [publisher] name="http.put p-queued/k-q@2" kind=Client trace=099b5bd9fd248d2e63fff7c4a883c799 span=b1c801fedecc70bb parent=none links=[]
  [publisher] name="publish p-queued/k-q@2" kind=Producer trace=0129b6299e429b7bd8ff55d893e5d90b span=72f09459efe76a01 parent=none links=[]
  [publisher] name="http.put p-held/k-h@1" kind=Client trace=a2c93e4ce615633258186fc8e6028be6 span=02321241a42c0f4c parent=none links=[]
  [publisher] name="publish p-held/k-h@1" kind=Producer trace=87f346a745eb535978939820e1d4c33a span=fc4ea5e150d95c9c parent=none links=[]
  [publisher] name="http.put p-held/k-h@2" kind=Client trace=34e5f0b1a6e9060475b4c91a2431f7ec span=0de81dfc82f2acb3 parent=none links=[]
  [publisher] name="publish p-held/k-h@2" kind=Producer trace=8a680245238c4d2f3d6603a4be41f761 span=b462ad530fba278b parent=none links=[]
  [consumer-1] name="receive p-queued" kind=Client trace=bfa2349ef62a8b41838acc4d41354d0a span=77b080e0990b18c1 parent=none links=[0129b6299e429b7bd8ff55d893e5d90b:72f09459efe76a01[ts=pub=q2]]
  [consumer-1] name="settle.ack p-queued/k-q@2" kind=Client trace=32116b1790047e86340927bf67ef92f6 span=dc5adf8d624647a4 parent=c7b0a5e0bd3ff47e links=[0129b6299e429b7bd8ff55d893e5d90b:72f09459efe76a01[ts=pub=q2]]
  [consumer-1] name="process p-queued/k-q@2" kind=Consumer trace=32116b1790047e86340927bf67ef92f6 span=c7b0a5e0bd3ff47e parent=none links=[0129b6299e429b7bd8ff55d893e5d90b:72f09459efe76a01[ts=pub=q2]]
  [consumer-1] name="receive p-held" kind=Client trace=3c501e0620c9ea62054e5c0f2f1999eb span=6d443063e5405390 parent=none links=[87f346a745eb535978939820e1d4c33a:fc4ea5e150d95c9c[ts=pub=a]]
  [consumer-1] name="process p-held/k-h@1" kind=Consumer trace=4f4f82737520223ecc52e5f216c29557 span=023a7cafe12d4c6a parent=none links=[87f346a745eb535978939820e1d4c33a:fc4ea5e150d95c9c[ts=pub=a]]
  [consumer-2] name="receive p-held" kind=Client trace=124f4c65f7cefcd326ef5364dc69b9e2 span=d793f9c47d1a6a94 parent=none links=[8a680245238c4d2f3d6603a4be41f761:b462ad530fba278b[ts=pub=b]]
  [consumer-2] name="settle.ack p-held/k-h@2" kind=Client trace=fb4aea7041fe9b9e9876361f1c467b1f span=372de83f716173dd parent=11bffd5420f1febf links=[8a680245238c4d2f3d6603a4be41f761:b462ad530fba278b[ts=pub=b]]
  [consumer-2] name="process p-held/k-h@2" kind=Consumer trace=fb4aea7041fe9b9e9876361f1c467b1f span=11bffd5420f1febf parent=none links=[8a680245238c4d2f3d6603a4be41f761:b462ad530fba278b[ts=pub=b]]
  ASSERT OK: queued supersede won O_q2 (0129b6299e429b7bd8ff55d893e5d90b); held A kept O_A (87f346a745eb535978939820e1d4c33a) on lease-read while B deferred; promoted B linked only O_B (8a680245238c4d2f3d6603a4be41f761)

=== Scenario 3: release redelivery (one unchanged origin, two linked processing spans) ===
  [publisher] name="http.put p-redel/k-r@1" kind=Client trace=97877cadf7a6339112f4e2839450bbbb span=0f338d944ea0ec76 parent=none links=[]
  [publisher] name="publish p-redel/k-r@1" kind=Producer trace=7316543a3e8fde983ef701317bfddfd7 span=88aa619762fa715e parent=none links=[]
  [consumer-1] name="receive p-redel" kind=Client trace=93ea6f363425437f567f193bddc049b3 span=519ee7f004508ab9 parent=none links=[7316543a3e8fde983ef701317bfddfd7:88aa619762fa715e[ts=pub=r1]]
  [consumer-1] name="process p-redel/k-r@1" kind=Consumer trace=690905387aca54bf1a9073e6446be322 span=cf89ee76735ae002 parent=none links=[7316543a3e8fde983ef701317bfddfd7:88aa619762fa715e[ts=pub=r1]]
  [consumer-2] name="receive p-redel" kind=Client trace=eaa32df3c7ae49c172740ee90d26dbf7 span=a3cbebccd2f71b8b parent=none links=[7316543a3e8fde983ef701317bfddfd7:88aa619762fa715e[ts=pub=r1]]
  [consumer-2] name="settle.ack p-redel/k-r@1" kind=Client trace=b3d5528d6b53daadda9b536dfcbcb24c span=24b497644499c8bd parent=f12a2f0234750e4e links=[7316543a3e8fde983ef701317bfddfd7:88aa619762fa715e[ts=pub=r1]]
  [consumer-2] name="process p-redel/k-r@1" kind=Consumer trace=b3d5528d6b53daadda9b536dfcbcb24c span=f12a2f0234750e4e parent=none links=[7316543a3e8fde983ef701317bfddfd7:88aa619762fa715e[ts=pub=r1]]
  ASSERT OK: attempt 1 (690905387aca54bf1a9073e6446be322:cf89ee76735ae002) and attempt 2 (b3d5528d6b53daadda9b536dfcbcb24c:f12a2f0234750e4e) both link unchanged origin 7316543a3e8fde983ef701317bfddfd7:88aa619762fa715e

=== Scenario 4: mixed-context batch publish (POST /records) and batch pull ===
  [publisher] name="publish.row k1@1" kind=Producer trace=bb53095dd358059dcdea314301b1731c span=05859c12833d3d63 parent=none links=[]
  [publisher] name="publish.row k1@2" kind=Producer trace=73735db8e0d3e3c2d1ad49a374c19c4e span=70a341be4e7f8408 parent=none links=[]
  [publisher] name="publish.row k3@1" kind=Producer trace=a81762a6680856afabb438acf6b05186 span=0b2f33e251e51ec7 parent=none links=[]
  [publisher] name="publish.row batch-hop" kind=Producer trace=150f96a36e48c00a97003fb003829b7d span=34da0099f2467645 parent=none links=[]
  [consumer-batch] name="receive p-batch" kind=Client trace=fb0cae343b78843eae6776c9b281ad6b span=699453c358a73fdd parent=none links=[73735db8e0d3e3c2d1ad49a374c19c4e:70a341be4e7f8408[ts=pub=b2], a81762a6680856afabb438acf6b05186:0b2f33e251e51ec7[ts=pub=b3]]
  [consumer-batch] name="settle.ack p-batch/k1@2" kind=Client trace=faee988437c06d09a6f6f6c72b14a568 span=aa30e626d5675f9d parent=9e3978b6b185d7d6 links=[73735db8e0d3e3c2d1ad49a374c19c4e:70a341be4e7f8408[ts=pub=b2]]
  [consumer-batch] name="process p-batch/k1@2" kind=Consumer trace=faee988437c06d09a6f6f6c72b14a568 span=9e3978b6b185d7d6 parent=none links=[73735db8e0d3e3c2d1ad49a374c19c4e:70a341be4e7f8408[ts=pub=b2]]
  [consumer-batch] name="settle.ack p-batch/k2@1" kind=Client trace=f876d94b9552f3235b73f9f5c490c6b3 span=ed97d3784597f437 parent=e987e7b04dcb8846 links=[]
  [consumer-batch] name="process p-batch/k2@1" kind=Consumer trace=f876d94b9552f3235b73f9f5c490c6b3 span=e987e7b04dcb8846 parent=none links=[]
  [consumer-batch] name="settle.ack p-batch/k3@1" kind=Client trace=55cd8344ba81a720b592265be3eac188 span=8c212c1711e64102 parent=b62ca81672cfd744 links=[a81762a6680856afabb438acf6b05186:0b2f33e251e51ec7[ts=pub=b3]]
  [consumer-batch] name="process p-batch/k3@1" kind=Consumer trace=55cd8344ba81a720b592265be3eac188 span=b62ca81672cfd744 parent=none links=[a81762a6680856afabb438acf6b05186:0b2f33e251e51ec7[ts=pub=b3]]
  ASSERT OK: batch pull kept winning k1 origin O_2 (73735db8e0d3e3c2d1ad49a374c19c4e) and 0 links for k2

=== Scenario 5: no-context control (HTTP traceparent header ignored as origin) ===
  [consumer-control] name="receive p-ctrl" kind=Client trace=de892dae22599891ce86297725e8afba span=f69446fe6c74ca20 parent=none links=[]
  [consumer-control] name="process p-ctrl/k-none@1" kind=Consumer trace=d4030117370d96133bae49636cd1d626 span=23b3d907fed91575 parent=none links=[]
  ASSERT OK: HTTP traceparent header was not stored; pull/lease omitted trace_context; consumer spans have 0 links

=== Scenario 6: W3C validation and refusal-order edge cases ===
  ASSERT OK: all W3C-invalid traceparent/tracestate/baggage inputs refused 400; payload_too_large outranks trace_context (413); queue untouched (no_pocket)
test t69_option_c_end_to_end_trace_propagation ... ok

test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.03s
```

##### Command 2 (`46b28f1`) — `cargo test --locked -p libpachinko --lib` (exit `0`)

```text
    Finished `test` profile [optimized + debuginfo] target(s) in 0.10s
     Running unittests src/lib.rs (target/debug/deps/libpachinko-a8e26896f2e5ce51)

running 37 tests
test clock::tests::advancing_saturates_at_the_largest_timestamp ... ok
test clock::tests::clones_of_a_fake_clock_share_one_instant ... ok
test error::tests::every_variant_says_what_was_refused ... ok
test ids::tests::a_held_record_keeps_its_parts ... ok
test ids::tests::a_marked_record_keeps_its_parts ... ok
test ids::tests::display_and_parse_round_trip_the_edges ... ok
test ids::tests::is_uuid_v7_checks_both_version_and_variant ... ok
test ids::tests::names_convert_from_text_and_display_as_it ... ok
test ids::tests::parsing_refuses_every_other_form ... ok
test ids::tests::payloads_hold_bytes ... ok
test ids::tests::ranks_order_by_value ... ok
test lease_ids::tests::counter_carries_across_variant_and_rolls_timestamp_only_when_full ... ok
test lease_ids::tests::counting_source_starts_at_zero_per_tick_and_rises_within_a_tick ... ok
test lease_ids::tests::non_canonical_last_inputs_produce_the_smallest_higher_uuid_v7 ... ok
test lease_ids::tests::out_of_range_timestamp_and_end_of_ids_return_their_errors ... ok
test lease_ids::tests::seeded_l4_layout_places_guard_random_and_zero_low_bits_and_carries ... ok
test queue::leases::tests::an_ended_lease_leaves_both_indexes_and_keeps_its_expiry ... ok
test queue::leases::tests::check_and_release_with_report_not_active_before_not_yours ... ok
test queue::leases::tests::due_reads_the_due_prefix_and_the_entry_that_stops_it ... ok
test queue::leases::tests::equal_expiry_due_order_follows_grant_order_not_id_or_extension_order ... ok
test queue::leases::tests::reserving_a_grant_sequence_at_u128_max_rebases_without_wrapping_or_tying ... ok
test queue::leases::tests::two_leases_sharing_an_expiry_keep_their_own_entries ... ok
test queue::pull::tests::a_repeated_lease_id_refuses_the_claim_and_changes_nothing ... ok
test queue::pull::tests::a_source_that_repeats_the_last_id_is_drawn_twice_and_refused ... ok
test queue::pull::tests::the_batch_size_is_the_limit_capped_and_floored_at_zero ... ok
test queue::renew::tests::the_consumer_index_holds_an_id_only_while_it_holds_a_lease_across_a_release ... ok
test queue::renew::tests::the_expiry_index_holds_one_entry_per_lease_after_each_extension ... ok
test queue::shed::tests::take_due_removes_the_prefix_and_reads_one_entry_past_it ... ok
test queue::tests::every_queue_is_clone_debug_send_sync_and_static ... ok
test queue::tests::nothing_is_kept_for_a_consumer_id_that_holds_no_lease ... ok
test queue::tests::now_never_goes_back_when_the_clock_does ... ok
test records::memory::tests::the_outstanding_index_is_exactly_the_held_keys_by_position ... ok
test records::memory::tests::end_lease_visits_only_the_held_keys ... ok
test records::tests::positions_order_by_value ... ok
test tests::the_version_is_the_manifests ... ok
test timestamp::tests::adding_a_duration_counts_whole_milliseconds ... ok
test timestamp::tests::adding_saturates_at_the_largest_timestamp ... ok

test result: ok. 37 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
```

##### Command 3 (`46b28f1`) — `cargo test --locked -p pachinko --test http --test batch_publish` (exit `0`)

```text
   Compiling pachinko v0.1.0 (/home/antigravity/BiscuitBin/pachinko-spike-t69/crates/pachinko)
    Finished `test` profile [optimized + debuginfo] target(s) in 5.22s
     Running tests/batch_publish.rs (target/debug/deps/batch_publish-281ccb5fb402bf77)

running 15 tests
test a_batch_body_with_an_unknown_field_is_bad_request_and_applies_no_row ... ok
test a_batch_answers_one_outcome_per_row_in_order_and_applies_rows_independently ... ok
test a_batch_row_with_an_unknown_field_is_bad_request_naming_the_row_and_applies_no_row ... ok
test a_batch_is_published_at_post_records ... ok
test a_chunked_body_over_the_cap_is_body_too_large_whatever_its_content_type ... ok
test a_body_over_the_cap_is_body_too_large_and_a_body_at_the_cap_is_accepted ... ok
test a_lease_action_body_over_the_cap_is_body_too_large ... ok
test a_malformed_json_content_type_is_a_bad_request ... ok
test a_refusal_of_a_later_row_leaves_the_valid_first_row_unapplied ... ok
test a_payload_over_the_limit_is_payload_too_large_on_both_routes_and_the_limit_is_accepted ... ok
test a_row_that_is_not_base64_is_refused_before_an_earlier_row_over_the_payload_limit ... ok
test malformed_json_an_empty_batch_and_a_non_base64_payload_are_bad_requests ... ok
test more_rows_than_the_limit_are_too_many_rows_and_the_limit_itself_is_accepted ... ok
test the_batch_routes_old_path_no_longer_exists ... ok
test the_largest_single_publish_and_the_largest_batch_the_caps_allow_are_accepted ... ok

test result: ok. 15 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.09s

     Running tests/http.rs (target/debug/deps/http-9e202bf9baf5ce9c)

running 29 tests
test a_changed_mark_is_refused_as_mark_conflict_and_changes_nothing_over_http ... ok
test a_malformed_lease_id_is_bad_request ... ok
test a_nack_marks_a_held_record_without_redelivery_over_http ... ok
test a_lease_nobody_renews_lapses_and_its_record_goes_to_another_consumer ... ok
test a_nack_with_an_unknown_field_is_bad_request_and_changes_nothing ... ok
test a_positive_limit_returns_at_most_that_many_oldest_first_and_later_pulls_continue ... ok
test a_publish_with_an_unknown_field_is_bad_request_and_lands_nothing ... ok
test a_pull_by_a_consumer_id_never_seen_before_claims_a_pocket_over_http ... ok
test a_pull_with_an_unknown_field_is_bad_request_and_claims_nothing ... ok
test a_pull_with_no_queued_pocket_returns_no_pocket_not_an_error ... ok
test a_release_requeues_or_idles_the_pocket_over_http ... ok
test a_release_with_an_unknown_field_is_bad_request_and_changes_nothing ... ok
test a_renew_answers_the_new_expiry_over_http ... ok
test a_renew_with_an_unknown_field_is_bad_request_and_changes_nothing ... ok
test a_request_that_cannot_be_read_is_bad_request ... ok
test a_zero_limit_pull_claims_a_pocket_and_returns_an_empty_batch ... ok
test an_ack_marks_a_held_record_and_a_repeat_answers_the_same_over_http ... ok
test a_nack_resets_the_expiry_count_over_http ... ok
test an_ack_with_an_unknown_field_is_bad_request_and_changes_nothing ... ok
test an_equal_rank_publish_is_409_equal_rank_and_says_it_is_rejected ... ok
test an_old_lease_is_refused_after_the_pocket_is_claimed_again_over_http ... ok
test each_lease_action_by_a_consumer_id_never_seen_before_is_answered_by_the_lease_refusals ... ok
test large_ranks_keep_full_precision_across_supersede_and_stale ... ok
test payload_bytes_and_keys_round_trip_unchanged ... ok
test readyz_answers_204_while_serving_and_a_publish_answers_under_the_default_timeout ... ok
test the_join_routes_no_longer_exist ... ok
test the_lease_read_by_a_consumer_id_never_seen_before_answers_204 ... ok
test two_callers_with_one_consumer_id_share_one_lease_over_http ... ok
test an_ack_resets_the_expiry_count_over_http ... ok

test result: ok. 29 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 2.15s
```

##### Extra lint and format checks (`46b28f1`, outside Stop 3's three named commands, per `H2` / `K18`)

- `cargo clippy --locked --offline --workspace --all-targets -- -D warnings` (exit `0`):

```text
    Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.15s
```

- `cargo fmt --check` (exit `0`, empty stdout/stderr, `0` bytes).

### Checkpoint T69-1b adversarial review (2026-12-11, at `adf4670`, resolved at `46b28f1`)

- **Harness, models and triage:** four read-only reviews over `b750c55..adf4670` and the
  Step 10 hand-back by **Codex Sol** (`gpt-6.2-sol`) and **Codex Astra** (`gpt-6-astra`),
  both lenses (`conformance` and `breakage`) each; triage by a separate subagent
  (`ai_tmp/review/T69-1b/verdicts.md` on the manager machine).
- **Merged verdicts:** `34` reviewer IDs merged to `19` findings — `17` valid (`0` HIGH;
  every finding medium or low, so no second round), `1` invalid (`K09`), `1` out of scope
  (`K14`, carried to Notes for Stop 4).
- **Per-finding verdicts and actions (`K01`–`K19`):**
  - `K01` (**valid** -> `S3` at `46b28f1`): span kinds were printed but not asserted;
    added `assert_kinds` in `dump_spans` checking every exported span's `SpanKind`.
  - `K02` (**valid** -> `S4` at `46b28f1`): Scenario 1 did not assert that the exported
    `publish orders/o-1@1` span matched the stored origin IDs; added assertion.
  - `K03` (**valid** -> `S1` at `46b28f1`): validator rejected empty/whitespace-only
    `tracestate`, violating W3C and breaking SDK-default injection (`""`); fixed validator,
    updated unit test, and added `scenario_1b_sdk_default_empty_tracestate` (`o-2`).
  - `K04` (**valid** -> `S2` at `46b28f1`): 32-member `tracestate` cap counted only
    non-empty entries; fixed to count every list-member including empty ones, with unit
    and HTTP tests (`k=v` plus 32 commas).
  - `K05` (**valid** -> `H5` + Notes for Stop 4): documented `opentelemetry_sdk 0.31.0`
    extractor/parser stricter limits (flags > `02`, empty members/whitespace in
    `tracestate`) as Lesson 5 and a Stop 4 policy item.
  - `K06` (**valid** -> `S5` at `46b28f1`): consumer `extract` could fall back to an
    ambient context on a malformed reply; switched to
    `extract_with_context(&Context::new(), ...)`.
  - `K07` (**valid** -> `S6` at `46b28f1`): `ureq::Agent` could pick up an environment
    proxy on loopback; added `.proxy(None)`.
  - `K08` (**valid** -> `S9` at `46b28f1` + `H4`): added HTTP refusals for `Upper=1`,
    `a=1,a=2`, `noequals` and 33-member `tracestate`, and qualified Lesson 4 on
    unexercised HTTP duplicate JSON keys and out-of-contract unit tests.
  - `K09` (**invalid**): triaged invalid by the separate triage subagent
    (`ai_tmp/review/T69-1b/verdicts.md`); no change applied.
  - `K10` (**valid** -> `S9` at `46b28f1` + `H6` + Notes for Stop 4): pinned
    `Sampler::AlwaysOn` and `with_max_links_per_span(128)` against `OTEL_*` env vars,
    added swapped-row batch refusal-order test (`413`), clarified stdout determinism vs
    random SDK IDs (`H6`), and noted deterministic `IdGenerator` for Stop 4.
  - `K11` (**valid** -> `S7` at `46b28f1`): `assert_single_link` now compares
    `trace_flags`, and Scenario 2b's lease-read check compares `trace_flags`,
    `tracestate` (`pub=a`) and `rank` (`1`).
  - `K12` (**valid** -> `H3` + Notes for Stop 4): qualified Lesson 3 that shed/dead-letter
    hand-off is coded but not exercised by the spike tests; carried to Notes for Stop 4.
  - `K13` (**valid** -> `S8` at `46b28f1`): expanded Scenario 4 (`send_mixed_batch`) with
    traced `new_key` row `k3` and a separate HTTP transport `traceparent` header,
    asserting receive links `[O_2, O_3]` (never the transport hop via `assert_link_ids`)
    and `process k3` linking only `O_3`.
  - `K14` (**out of scope** -> Notes for Stop 4): superseding an already deferred version
    while A is held and an untraced winner over a traced loser lie outside Stop 3's
    contracted supersede paths; carried to Notes for Stop 4.
  - `K15` (**valid** -> Notes for Stop 4): `PocketRecords` default `*_with_trace` methods
    silently discard context; production design should avoid such defaults (e.g. a
    `Version` value struct).
  - `K16` (**valid** -> Notes for Stop 4): production code requires doctests on every new
    public item (`AGENTS.md`); throwaway spike is not gated on `just check`.
  - `K17` (**valid** -> Notes for Stop 4): production code requires a `thiserror` enum for
    validation errors (invariant 10); throwaway spike is not gated on `just check`.
  - `K18` (**valid** -> `H2` at `46b28f1`): replaced unquoted `clippy`/`fmt` claim with
    quoted outputs at `46b28f1`, labelled as extra checks outside Stop 3's three named
    commands.
  - `K19` (**valid** -> `H1`): corrected lockfile delta to list `js-sys` and note
    dependency-list updates on existing entries (`futures-util`, `getrandom`, `rand`,
    `rand_core`, `r-efi`) with no existing package version changed.

#### Notes for Stop 4 (from `T69-1b`, no change in T69)

- **`K14` (out of scope):** the spike does not exercise superseding an already deferred
  version while A is held (`Supersede`, held with deferred) or an untraced winner over a
  traced loser; both lie beyond the contracted supersede paths (queued supersede and
  defer-behind-held), and a production change should test them.
- **`K12`:** shed and dead-letter context retention needs tests in any implementation: a
  `libpachinko` unit test, or the deferred shed reader.
- **`K05`:** a policy is needed for `trace-flags` above `02` and for `tracestate` empty
  members and whitespace (store verbatim, normalise, or refuse), accounting for the
  reference SDK's stricter parser.
- **`K15`:** the spike's `PocketRecords` default methods silently discard context; a
  production design should avoid such defaults, for example with a `Version` value struct
  (as Lesson 3 notes).
- **`K16` and `K17`:** production code needs doctests on every new public item
  (`AGENTS.md`) and a `thiserror` enum for validation errors (invariant 10); the
  throwaway spike is not gated on `just check`.
- **`K10`:** if exact, diffable stdout is wanted in tests, a deterministic `IdGenerator`
  would provide it.

#### Gate and local spike repro before Stop 4 (2026-12-12, manager-run locally)

- **Gate at `1aefbb7` (2026-12-12):** `just check-docs` exited `0`; `just check` exited
  `0`, ending `All checks passed and the worktree is unchanged.`;
  `git status --short --untracked-files=all` empty.
- **Manager local repro of `spike/t69-trace-propagation` at `46b28f1`
  (`2026-12-12T00:35:01Z`, separate worktree):** `git status --short --untracked-files=all`
  clean before and after; Command 1 exited `0` (`1 passed`), Command 2 exited `0`
  (`37 passed`), Command 3 exited `0` (`15` and `29 passed`). The changed lines of
  `adf4670..46b28f1` equal the triage patch exactly.
- **Outside read before Stop 4 (2026-12-12):** Codex Astra (`gpt-6-astra`) read on fit
  with encoded intent; it agreed with options and policies `1` to `8` as ruled below.

### Stop 4 — Maintainer's ruling and Decision `0033` (step 11, 2026-12-12)

- **Authorised exact-ref fetch of `quint-spec` (2026-12-12):**
  `git fetch origin '+refs/heads/quint-spec:refs/remotes/origin/quint-spec'` exited `0`,
  advancing `origin/quint-spec` from `6778e9b` to `5d4b9fb`. `origin/quint-spec` is
  **not** merged into `ticket/t69-distributed-tracing-research` yet (step 13 merges it).
  Four pull requests merged onto `origin/quint-spec` since `6778e9b`:
  - PR `#93` (`2df967e`): `ticket/t51-answers` (`T51`, action answers and batch
    `expires_at`);
  - PR `#95` (`6229110`): `ticket/t46-no-claim-without-records` (`T46`,
    `PullClaimsNothing` and `limit >= 1` to claim);
  - PR `#96` (`f965553`): `ticket/t48-bound-rank-to-signed-64-bit` (`T48`, signed 64-bit
    rank bound; also drafted `T67` and `T68`);
  - PR `#94` (`5d4b9fb`): `ticket/t47-start-rule-and-config-bounds` (`T47`,
    `StartDeployment`, `ConfigRefused` and config bounds).
- **Number check on `origin/quint-spec` (`5d4b9fb`):**
  - `0033` is **free** (no file `docs/decisions/0033-*.md`, no entry in
    `docs/manifest.yml`, no row in `docs/decisions/README.md`; highest decision on
    `origin/quint-spec` is `0027-no-joining.md`).
  - `T70` is **free** (no file `tickets/T70-*.md`, no row in `tickets/README.md`; highest
    tickets on `origin/quint-spec` are `T60`, `T67` and `T68`).
- **Maintainer's Stop 4 rulings (2026-12-12, question dialog — rulings, not
  recommendations; `"(Recommended)"` marks the option suggested in the dialog):**
  1. **Option:** `"C now (Recommended)"` — A first-class W3C `trace_context` field.
     Pachinko emits no spans and takes no OpenTelemetry dependency. Service spans would
     be a later, separate decision (`E1` shape, driven by pure outcomes, never a
     `libpachinko` effect trait, if ever adopted).
  2. **Attachment and shed:** `"Version; retain both fields (Recommended)"` — One context
     per version. `SupersededRecord` and `DeadLetter` keep `traceparent` and `tracestate`
     until decay or early reclaim.
  3. **Semantics:** `"Adopt as written (Recommended)"` — The six worked cases and the
     batch link and truncation policy in `docs/explanation/distributed-tracing.md`, as
     written.
  4. **Wire:** `"JSON only, 400, no baggage (Recommended)"` — Origin travels only in the
     JSON body, on single `PUT` and on each batch row. HTTP `traceparent` and `tracestate`
     describe the hop and are never stored, with no fallback or merge. Malformed
     `trace_context` is refused `400`, including a missing `traceparent` and duplicate or
     unknown keys. Invalid HTTP trace headers are ignored. Flags are preserved and the
     consumer samples. Baggage is never stored, returned or exported.
  5. **Values:** `"Verbatim, caps, 400 over (Recommended)"` — W3C-valid values are stored
     byte for byte, including flags above `02`, empty `tracestate` members and optional
     whitespace. Version `00` is exactly `55` bytes; a future version is accepted by W3C's
     forward-compatible parsing, capped at `128` bytes. `tracestate` is capped at `512`
     bytes and `32` members, counting empties; above either, `400`. These caps are local
     policy, not W3C validity limits.
  6. **Refusals:** `"Route 400, lease read uncapped (Recommended)"` — Shape is checked at
     deserialisation. W3C and byte checks are a route check after `413 payload_too_large`
     and before any batch row is applied. The answer is a plain `400 bad_request`, with
     the row path in a batch. No new refusal in the specification. The lease read returns
     the whole held set, uncapped.
  7. **Record:** `"Write 0033 now (Recommended)"` — Decision `0033` in `T69`, accepted and
     not yet implemented.
  8. **Follow-ups:** `"One T70 after T60 (Recommended)"` — One vertical `T70`, depending
     on `T60`, landing Option C end to end. `T71` is unused.
- **Decision `0033` and handbook update (step 11 remainder):**
  - Wrote `docs/decisions/0033-distributed-tracing-context-propagation.md` (house format
    of `0025`, `0026` and `0027`, strictly inward-only with zero outward links, accepted
    and not yet implemented).
  - Registered `0033` in `docs/manifest.yml`
    (`canonical_for: ["decision_distributed_tracing"]`, `59` pages and `60` canonical
    topics), `docs/decisions/README.md` (table row and `The numbering` paragraph), and
    `docs/README.md` (under `Decisions`).
  - Updated `docs/explanation/distributed-tracing.md` (still strictly inward-only) to
    state the `2026-12-12` Option C ruling owned by Decision `0033`, keep the options
    analysis as what was weighed, label the recommendation as the one that was put, and
    align every previously undecided passage with Decision `0033`.
- **MANAGER TO RUN (on Step 11 commit `57226aa`):**
  - `just check-docs`
  - `just check`

### Step 12 — Follow-up impact list and Stop 5 draft (`T70`, 2026-12-12)

- **Authorised exact-ref fetch of `quint-spec` (step 12, 2026-12-12):**
  `git fetch origin '+refs/heads/quint-spec:refs/remotes/origin/quint-spec'` exited `0`;
  `origin/quint-spec` remains at `5d4b9fb`. Confirmed on `origin/quint-spec` (`5d4b9fb`)
  that `T70` (and `T71`, unused per Stop 4) are **free** (no `tickets/T70-*.md` or
  `tickets/T71-*.md` file, no `T70` or `T71` row in `tickets/README.md`).
- **Re-read impact list for `T70` (under Decision `0033`, Option C end to end, depending
  on `T60` and `T69`, with `T71` unused):**
  - **Specification (`docs/specs/pachinko.allium`):** Vocabulary entry for trace context
    (pure per-version W3C origin data, keeping `Never message` and adding no borrowed
    domain term); `TraceContext` value type (`traceparent` and optional `tracestate`,
    exact Allium 3.6.1 syntax trialled at `T70` step 1); optional `trace_context` on
    `Record`, `held_trace_context` (`when status = held`) on `Record` with
    `HeldCopiesAgree` extended to cover `held_trace_context = trace_context` when
    `deferred_position = null`; optional `trace_context` on `SupersededRecord` and
    `DeadLetter`; `Publish` and its five rules (`PublishIntoNewPocket`, `PublishNewKey`,
    `Supersede`, `DeferBehindHeldVersion`, `DropStalePublish`) carrying and shedding
    `trace_context` (with an absent winning publish clearing it, never inheriting the
    replaced version's context); `HoldRecord` copying `trace_context` to
    `held_trace_context`; the six lease-end `Freed` rules preserving `held_trace_context`
    onto `SupersededRecord` and `DeadLetter` and promoting deferred `trace_context`;
    `Consuming` surface `exposes` exposing `record.held_trace_context` and `Batch`
    carrying each held record's context. **No new refusal** in `Publishing` or
    `Consuming` (Decision `0033` keeps wire validation on the transport side).
  - **Quint model (`quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/verify.txt`,
    `docs/decisions/0022-quint-model-of-the-queue.md`, `.github/workflows/ci.yml`
    [conditional if `quint/verify.txt`'s `pass-shards` changes], plus any trace/replay
    files if landed on `T70`'s base):** at `origin/quint-spec` (`5d4b9fb`),
    `quint/pachinko.qnt` lacks dead letters (`QM06`), deferral (`QM07`), held supersede
    (`QM07`), lapse (`QM08`) and decay (`QM09`); at `T70` Stop 1 state what is modelled,
    which trace properties and mutants cover the reachable transitions (putting origin on
    each `HandedRecord`, modelling both absence and distinguishable origins), and which
    missing transitions would need a scope decision. Keep `quint/verify.txt`'s bound
    unweakened; any shard-count change updates `.github/workflows/ci.yml` in the same
    ticket with per-job timing evidence under Decision `0022`'s 20-minute ceiling, and
    re-checks `T67` / `T68` if either has landed.
  - **Rust library (`crates/libpachinko/`):** `src/lib.rs`, `src/ids.rs` (required:
    defines `HeldRecord` and `MarkedRecord`, beside optional new `src/trace_context.rs`),
    `src/queue.rs` (required: its `RcRecords` `compile_fail` doctest implements
    `PocketRecords` and must still fail for its intended `Send + Sync` reason),
    `src/queue/types.rs`, `src/queue/renew.rs` (required: `keep_ended` constructs both
    `SupersededRecord` and `DeadLetter` on release and lapse, and `Queue::release` at
    `5d4b9fb` returns `Result<(PocketFate, LeaseId), LeaseActionError>`),
    `src/records.rs`, `src/records/memory.rs`, `src/records/contract.rs`,
    `src/queue/publish.rs`, `src/queue/pull.rs`, `src/queue/pockets.rs`,
    `src/queue/shed.rs`, `src/queue/expiry.rs`, `src/queue/inspect.rs`. Add pure
    `#[non_exhaustive]` value types (`Send + Sync + 'static`, `Clone`, `Debug`,
    `PartialEq`, `Eq`, `Hash`) with asserting doctests on every new public item (`K16`):
    `TraceContext` and a pure `Version` value struct (replacing wide positional parameter
    lists on `PocketRecords` with **no context-dropping default methods**, addressing
    `K15`, and updating `PocketRecords::supersede` to return the full loser `Version`,
    context included, rather than only rank and payload); carry `Option<TraceContext>`
    through `Publication`, `HeldRecord`, `MarkedRecord`, `RecordView`, `EndedVersion`,
    `SupersededRecord` and `DeadLetter` (shed trace retention is expected `T70` behaviour;
    `T69` did not exercise it). Zero changes to `crates/libpachinko/Cargo.toml`,
    `scripts/check-effects.sh` or `crates/libpachinko/clippy.toml` (`just effects` stays
    green with zero new deps). Update `crates/libpachinko/tests/` (`records_contract.rs`,
    `queue/counting.rs` [the `Counting` store], `queue/publish.rs`, `pull.rs`, `lease.rs`,
    `settle.rs`, `expiry.rs`, `decay.rs`, `invariants.rs`, `fixture.rs`, `walk.rs`,
    `walk/model.rs`), adding explicit tests for shed and dead-letter context retention
    (`K12`), superseding an already deferred version while A is held (`K14`), and an
    untraced winner tested separately for queued replacement, deferred replacement and
    first deferral (`K14`).
  - **Python double (`double/`):** `double/pachinko_double/model.py`, `publish.py`,
    `pull.py`, `lease_end.py`, `consuming.py`, `queue.py`, `invariants.py`,
    `inspection.py`, `__init__.py`; tests in `double/tests/test_publish.py`,
    `test_pull.py`, `test_deferral.py`, `test_lease_end.py`, `test_endings.py`,
    `test_expiry.py`, `test_invariants.py`, `test_interface.py`, `test_coverage.py`
    (`SCENARIO_COUNT`), plus `double/README.md` and `double/SPEC-NOTES.md`.
  - **HTTP service (`crates/pachinko/`):** new `src/trace_context.rs` (wired from
    `src/lib.rs`) with a `thiserror` validation error enum (`K17`, invariant 10)
    enforcing Decision `0033`'s exact W3C syntax and local caps (version `00` `55` bytes,
    future versions `01`–`fe` with optional `-` extension capped at `128` bytes,
    `tracestate` empty/OWS accepted and capped at `512` bytes and `32` list-members
    counting empties, verbatim storage including flags above `02` and empty/OWS members
    [`K05`]); updates to `src/http.rs`, `src/http/batch.rs`, `src/http/lease_read.rs`,
    `src/actor.rs` (JSON-only origin on `T60`'s `PUT /records/{*name}` and
    `POST /records`, derived serde struct with `#[serde(deny_unknown_fields)]`, route
    validation after `413 payload_too_large` answering plain `400 bad_request` with
    1-based `row N:` on batch before any row applies, HTTP
    `traceparent`/`tracestate`/`baggage` headers ignored with no fallback or merge,
    `trace_context` omitted when absent on pull and uncapped lease read). Zero changes to
    root `Cargo.toml`, `crates/pachinko/Cargo.toml` or `Cargo.lock` (no OpenTelemetry
    crate added). Tests in `crates/pachinko/tests/http.rs` and `tests/batch_publish.rs`
    (plus unit tests in `src/trace_context.rs`).
  - **Load generator (`loadgen/`):** compatibility without code changes is expected `T70`
    behaviour (not exercised by `T69`; `loadgen/src/client.rs` omits optional
    `trace_context` on publish and reads `record_key` from pull JSON objects), to be
    verified by `just test-loadgen` in `T70`.
  - **Documentation, catalog and changelog:** `docs/reference/http-api.md`,
    `docs/explanation/security-model.md`, `docs/reference/configuration.md` (note fixed
    source constants and zero new CLI flags; `BATCH_ENVELOPE_BYTES` unchanged because
    `trace_context` is optional), `docs/reference/testing.md` (new `SNNN` catalog rows
    taken from the next free IDs after `T52` and `T60` merge, each with both a Rust owner
    and a Python double mirror), `docs/reference/api.md`, `crates/libpachinko/README.md`,
    `docs/explanation/architecture.md`,
    `docs/decisions/0033-distributed-tracing-context-propagation.md` (updated Status line),
    `docs/decisions/README.md` (updated Decision `0033` status text),
    `docs/explanation/distributed-tracing.md` (implemented note) and `CHANGELOG.md`
    (both `Unreleased` sections, noting breaking `libpachinko` public API changes).
- **Stop 5 draft status:** drafted `tickets/T70-trace-context-propagation.md` and its
  `tickets/README.md` Index row and dependency-graph lines in `ai_tmp/` only (uncommitted)
  and pasted in the Stop 5 chat message. Neither `tickets/T70-*.md` nor
  `tickets/README.md` is edited or committed until the maintainer approves at Stop 5.
- **Manager gate at `bc60991` (2026-12-12):**
  - `just check-docs` exited `0`: `"Validated 59 pages and 60 canonical topics."`
  - `just check` exited `0`: `"All checks passed and the worktree is unchanged."`
  - `git status --short --untracked-files=all`: empty.

#### Pre-Stop-5 adversarial review (2026-12-12, over `1aefbb7..bc60991` and drafted `T70`)

- **Harness, models and scope:** manager-run read-only review on 2026-12-12 by **Codex Sol**
  (`gpt-6.2-sol`) and **Codex Astra** (`gpt-6-astra`), checked against `origin/quint-spec`
  (`5d4b9fb`), covering `1aefbb7..bc60991` (`docs/decisions/0033-distributed-tracing-context-propagation.md`,
  `docs/explanation/distributed-tracing.md`, `tickets/T69-distributed-tracing-research.md`)
  and the uncommitted `ai_tmp/T70-trace-context-propagation.md` draft. The maintainer has
  not answered Stop 5 yet.
- **Counts:** `19` findings (`A1`–`A7` on branch files; `B1`–`B12` on `T70` draft), all
  `19` **valid**, including **`4` valid HIGH** (`A1`, `B1`, `B2`, `B8`).
- **Verdicts and actions (branch files — `A1`–`A7` and `B2` impact list):**
  - `A1` (**HIGH**, valid, both reviewers, R1): made the W3C Section 3.2.4 future-version
    `traceparent` extension suffix optional everywhere (`01`–`fe` may end at byte `55` or
    be followed by `-` and extension characters up to `128` bytes) in Decision `0033`,
    `docs/explanation/distributed-tracing.md` and `ai_tmp/T70-trace-context-propagation.md`.
  - `A2` (valid): narrowed Decision `0033`'s refusal-order section to state only the two
    new transport stages (deserialisation shape check; route W3C/cap check after
    `413 payload_too_large` and before any batch row applies) relative to each endpoint's
    own landed order, noting `T60` settles `PUT /records/{*name}`'s own order.
  - `A3` (valid): removed remaining shed-retention conditionals (`"if shed retention keeps it"`,
    `"if shed retention is chosen"`, `"under shed retention"`) from
    `docs/explanation/distributed-tracing.md` (attachment table, Cases 2 and 3) and closed
    `T69`'s `## Open points` follow-up ordering entry (`T70` after `T60`, `T71` unused).
  - `A4` (valid): labelled every future Option E1 detail (feature/flag wiring, duplicate
    HTTP `traceparent` header handling, rate-capped sampling, Decision `0019` benchmark
    gate) in Decision `0033` and `docs/explanation/distributed-tracing.md` as an input to a
    future decision, not settled by Decision `0033`.
  - `A5` (valid): explicitly described shed trace retention and `loadgen` compatibility as
    expected `T70` behaviour (neither exercised by `T69`) in Decision `0033`,
    `docs/explanation/distributed-tracing.md`, `T69`'s Step 12 impact list and the `T70`
    draft.
  - `A6` (valid, R5): changed Decision `0033` to say `libpachinko` adds no new tracing
    effect trait (keeping its existing `Clock` and `LeaseIds` traits); per manager
    instruction, left the Question 6 comparison table row in
    `docs/explanation/distributed-tracing.md` (`Queue::release` returns
    `(PocketFate, Lease)`) for Step 13's merge with `origin/quint-spec` (`5d4b9fb`), and
    used `5d4b9fb`'s `(PocketFate, LeaseId)` signature in `T69`'s impact list and `T70`.
  - `A7` (valid): separated the two `opentelemetry_sdk 0.31.0` extraction losses in
    Decision `0033` and `T70` (version `00` flags above `02` reject the entire context and
    drop the origin link; empty or spaced `tracestate` members drop only vendor state while
    `trace_id` and `span_id` survive).
- **Verdicts and actions (uncommitted `ai_tmp/T70-trace-context-propagation.md` draft —
  `B1`–`B12`):**
  - `B1` (**HIGH**, valid): strengthened refusal-precedence tests to pair the same
    conflicting rows (W3C-invalid `trace_context` and oversized payload) in both row orders,
    kept batch atomicity as a separate case, and added a malformed-JSON-shape + oversized-payload
    pair pinning `400 bad_request` and its `records[n]` path.
  - `B2` (**HIGH**, valid, both reviewers, R2): updated both `T69`'s Step 12 impact list
    and `T70` with required `crates/libpachinko` paths at `5d4b9fb` (`src/ids.rs`,
    `src/queue/renew.rs`, `src/queue.rs` `RcRecords` `compile_fail` doctest,
    `tests/queue/counting.rs`), required `PocketRecords::supersede` to return the full
    loser `Version` (context included), and required testing untraced winners separately
    for queued replacement, deferred replacement and first deferral.
  - `B3` (valid): recorded in `T70` (and `T69`'s impact list) that at `5d4b9fb`
    `quint/pachinko.qnt` lacks dead letters, deferral, held supersede, lapse and decay;
    required Stop 1 to state what is modelled, which properties and mutants cover reachable
    transitions, and which missing transitions need a scope decision, with origin on each
    `HandedRecord` modelling absence and distinguishable origins.
  - `B4` (valid): required any change to `quint/verify.txt`'s shard count to update
    `.github/workflows/ci.yml` in the same ticket with per-job timing evidence under the
    20-minute ceiling, and required re-checking `T67` and `T68` at Step 1 if landed.
  - `B5` (valid): required evidence of held-context projection in both `PullWithinLease`
    and `PullClaimsFrontPocket`, reconciliation of every new or shifted
    `just plan-spec pachinko` obligation with an executed test (with a seeded break where
    practical) plus a closing `plan-spec` run, and both a Rust owner and a Python double
    mirror for every new catalog row.
  - `B6` (valid): added raw JSON fixtures on both `PUT` and batch rows (omitted, `null`,
    duplicate outer `trace_context` key, duplicate inner keys, wrong types), exact-boundary
    round trips (`512`B / `32` members) with one-over failing controls, and `traceparent`
    vectors at exact `55`B (version `00` and future version `01` with no suffix), `128`B
    and `129`B.
  - `B7` (valid): specified the lease-read test (`--max-pull-batch 1`, multiple pulls with
    distinct origins and one absent origin asserting the whole marked held set) and a
    separate batch test with more than `128` distinct origins asserting every wire record
    keeps its own.
  - `B8` (**HIGH**, valid, both reviewers, R3 and R4): hardened `T70`'s Verification spike
    guard to fail closed by resolving full commit IDs across `b750c55..46b28f1`
    (`adf467009fe18c58e84822478acb07619cb423c5` and
    `46b28f1a0420888a6dcb4c06c725b4b7120fc622`), treating any object-read error as failure
    rather than absence, verifying no commit in the range is an ancestor of `HEAD` or the
    base, adding a provenance review at `T70-3` diffing against the spike, and keeping the
    zero-OpenTelemetry-dependency check.
  - `B9` (valid): named the base as the branch the maintainer names at pickup
    (`origin/quint-spec` today, as for `T60` and `T69`, with `origin/main` as the default
    under `CONVENTIONS.md` §11) and verified `T60` and `T69` on that exact ref at pickup
    and at close.
  - `B10` (valid): placed the closing §14 review (`T70-3`) over the closing candidate
    before the final commit, followed by applying fixes, committing and requoting
    Verification at the resulting final `HEAD`.
  - `B11` (valid): required `T70` to update both Decision `0033`'s Status callout line and
    its status text in `docs/decisions/README.md`, with Verification checking the actual
    updated status text in both files rather than a bare `Landed` token.
  - `B12` (valid): placed `just check-toolchain` before the baseline `just check` at Step 0
    (and in Verification) with the `CONVENTIONS.md` §13 `PATH` note.
- **Manager gate at `02ee7b2` (2026-12-15):**
  - `just check-docs` exited `0`.
  - `just check` exited `0`: `"All checks passed and the worktree is unchanged."`
  - `git status --short --untracked-files=all`: empty.

#### Stop 5 answers from the maintainer (2026-12-15, question dialog)

Quoted verbatim from the maintainer's Stop 5 answers on 2026-12-15:

1. **Follow-up ticket `T70` text and `tickets/README.md` additions (`T71` unused):**
   `"Approve and commit (Recommended)"` — commit `tickets/T70-trace-context-propagation.md`
   exactly as last pasted (real Markdown), plus its `tickets/README.md` Index row and
   dependency-graph prose and lines; `T71` remains unused.
2. **Proceed to Step 13 (close out):**
   `"Yes, close it out (Recommended)"` — perform Step 13: fetch `quint-spec` and the spike
   branch by exact ref, merge `origin/quint-spec`, resolve conflicts keeping both sides'
   rows, reconcile every page and fact the merge moved, complete the hand-back while
   leaving `status: todo`, and hand back for `prek run shell-fences` before setting `done`.

- **Fresh exact-ref collision check before committing `T70` (2026-12-15):**
  - `git fetch origin '+refs/heads/quint-spec:refs/remotes/origin/quint-spec'` exited `0`;
    `origin/quint-spec` is at `5d4b9fb` (`5d4b9fb69e9b2b3c9f6cf9b88eaefbe0b44fa915`).
  - `git fetch origin '+refs/heads/spike/t69-trace-propagation:refs/remotes/origin/spike/t69-trace-propagation'`
    exited `0`; `origin/spike/t69-trace-propagation` is at `46b28f1`
    (`46b28f1a0420888a6dcb4c06c725b4b7120fc622`).
  - Confirmed on `origin/quint-spec` (`5d4b9fb`) that `0033`, `T70` and `T71` are still
    **free** (zero matching files in `docs/decisions/` or `tickets/`, zero `0033` row in
    `docs/decisions/README.md`, zero `T70` or `T71` row in `tickets/README.md`).
- **Committed follow-up ticket (`bec5885`):** wrote
  `tickets/T70-trace-context-propagation.md` verbatim from the approved Stop 5 draft and
  added its Index row and dependency-graph prose and lines to `tickets/README.md` (`T71`
  unused).

### Step 13 — Closing merge of `origin/quint-spec`, reconciliation and fence-lint hand-back (2026-12-15; `status: todo`)

- **Authorised exact-ref fetches (2026-12-15):**
  - `git fetch origin '+refs/heads/quint-spec:refs/remotes/origin/quint-spec'` exited `0`
    (`origin/quint-spec` at `5d4b9fb` / `5d4b9fb69e9b2b3c9f6cf9b88eaefbe0b44fa915`).
  - `git fetch origin '+refs/heads/spike/t69-trace-propagation:refs/remotes/origin/spike/t69-trace-propagation'`
    exited `0` (`origin/spike/t69-trace-propagation` at `46b28f1` /
    `46b28f1a0420888a6dcb4c06c725b4b7120fc622`).
- **Merge commit `8bce2b8` (`origin/quint-spec` `5d4b9fb` into
  `ticket/t69-distributed-tracing-research`; no rebase, no force-push):**
  - `docs/explanation/prior-art.md` auto-merged cleanly, preserving upstream's `T48`
    Option A ruling paragraph, `T46` `PullClaimsNothing` / `nothing_claimed` table update
    and `T51` landed-answers note alongside `T69`'s distributed-tracing section.
  - `tickets/README.md` merge conflict resolved keeping both sides' rows: `T46`, `T47`,
    `T48` and `T51` as `done`, `T67` and `T68` from `origin/quint-spec`, and `T69` and
    `T70` in numerical order, plus the updated dependency-graph prose and ASCII graph.
  - Protected paths match `origin/quint-spec` exactly
    (`git diff --cached --quiet origin/quint-spec -- docs/specs crates quint double Cargo.toml Cargo.lock`
    exited `0`), and `git diff --no-renames --name-only origin/quint-spec...HEAD` lists
    only the 9 allowed files.
- **Moved facts from `6778e9b..5d4b9fb` (`T51` `2df967e`, `T46` `6229110`, `T48` `f965553`,
  `T47` `5d4b9fb`) reconciled:**
  - **`T51` (action answers, now `done`):** `Queue::release` now returns
    `Result<(PocketFate, LeaseId), LeaseActionError>` instead of `(PocketFate, Lease)`
    (updated in `docs/explanation/distributed-tracing.md` Question 6 comparison table;
    already reflected in `T69` Step 12 impact list and `T70`). `Queue::ack` and
    `Queue::nack` now return `Result<Timestamp, LeaseActionError>` (`SettleOutcome`
    removed); `PullOutcome::Batch` carries `expires_at`; HTTP `/ack` and `/nack` answer
    `{"expires_at": ...}`, `/release` answers `{"pocket": ..., "lease_id": ...}`, and
    `/pull` batches carry `"expires_at"`.
  - **`T46` (`PullClaimsNothing`, now `done`):** `Pull` without a lease and `limit < 1`
    fires `PullClaimsNothing` (`PullOutcome::NothingClaimed`, HTTP
    `200 {"outcome": "nothing_claimed"}`), while `PullClaimsFrontPocket` requires
    `limit >= 1`. Under an active lease (`PullWithinLease`), `limit <= 0` still extends
    the lease and returns an empty batch, so `docs/explanation/distributed-tracing.md`'s
    lease-read note on `limit: 0` under a held lease stays accurate.
  - **`T48` (signed 64-bit rank bound, now `done`):** `docs/specs/pachinko.allium` adds
    `valid_rank` (`-2^63` to `2^63 - 1`) and `RankOutOfRange`; HTTP `PUT` and
    `POST /records` refuse out-of-range or non-integer ranks at JSON deserialisation with
    `400 bad_request` before reaching the owner task (`S112`, reflected in
    `docs/explanation/distributed-tracing.md` Question 7 item 5). `quint/verify.txt`
    raised `pachinko_walk pass-shards` from `10` to `22` (`.github/workflows/ci.yml`
    updated to 22 shards) and drafted `T67` and `T68` (already reflected in `T70`).
  - **`T47` (`StartDeployment` config bounds, now `done`):** `docs/specs/pachinko.allium`
    adds `StartDeployment` and `ConfigRefused`, `crates/libpachinko/src/config.rs` and
    `crates/pachinko/src/config.rs` validate the five spec config bounds together, and
    `double/pachinko_double/start.py` mirrors it (`S113`, `S114`; already reflected in
    `T70`).
  - Updated `docs/explanation/distributed-tracing.md` (`Current state`) to state that
    `T51`, `T48`, `T46` and `T47` have landed while `T60`, `T52` and deferred `T39` remain
    pending or deferred.
  - Confirmed `docs/decisions/0033-distributed-tracing-context-propagation.md` and
    `tickets/T70-trace-context-propagation.md` match the merged `5d4b9fb` tree without
    alteration (`T70` stays verbatim as approved at Stop 5).
  - Confirmed zero outward URLs in `docs/explanation/prior-art.md` changed since `58b2f27`
    (the commit covered by Stop 2's passing `just check-links-online` run).
- **Clean-worktree and status discipline:** no scratch or probe file is tracked (`ai_tmp/`
  is gitignored). `status:` remains **`todo`** in both
  `tickets/T69-distributed-tracing-research.md` and `tickets/README.md` until the manager
  runs the shell-fence lint below.
- **MANAGER TO RUN (before setting `status: done` and before `T69-2`):**
  - `prek run shell-fences --files tickets/T69-distributed-tracing-research.md tickets/T70-trace-context-propagation.md`
  - `just check-docs`
  - `just check`

### Checkpoint T69-2 adversarial review (round 1, at `30aa77c`)

- **Harness, models and triage:** four read-only reviews over `5d4b9fb...30aa77c` and the
  spike `b750c55..46b28f1` by **Codex Sol** (`gpt-6.2-sol`) and **Codex Astra**
  (`gpt-6-astra`), both lenses each; triage by a separate subagent
  (`ai_tmp/review/T69-2/verdicts.md` on the manager machine).
- **Merged verdicts:** `33` reviewer ids merged to `26` findings: `24` valid (`1` HIGH,
  `11` medium, `12` low) and `2` invalid (`M18`, `M21`).
- **Maintainer rulings during `T69-2` round 1 (2026-12-15, question dialog):**
  Quoted verbatim from the maintainer's answers on 2026-12-15:
  1. **Part C edits to the approved `T70`:** `"Allow the edits (Recommended)"` — apply all
     Part C fixes to `tickets/T70-trace-context-propagation.md`.
  2. **Explicit `"tracestate": null` inside `trace_context`:**
     `"Refuse with 400 (Recommended)"` — refused `400 bad_request` at deserialisation.
  3. **Characters after the 55-byte prefix of a future-version `traceparent`:**
     `"Header-safe ASCII only (Recommended)"` — printable ASCII (`0x20` to `0x7E`, space
     included) and horizontal tab (`0x09`) stored uninterpreted; any other character
     refused `400` in the route check.
  Because items 2 and 3 are now ruled, Decision `0033`,
  `docs/explanation/distributed-tracing.md` and `T70` record both rulings and their date
  (`2026-12-15`), and neither is put to `T70` step 2.
- **Verdicts and actions:**
  - `M01` (**HIGH**, valid): the prescribed derived serde struct also accepts a JSON array
    for `trace_context` (and a derived `Option<String>` accepts `"tracestate": null` as
    absent); Decision `0033`, the analysis page and `T70` now require an object or `null`,
    record the 2026-12-15 ruling refusing `"tracestate": null` with `400 bad_request`,
    name a way to enforce object-only decoding and list array and `null` vectors.
  - `M02` (medium, valid): "non-whitespace ASCII" for a future-version suffix was not in
    the Stop 4 ruling; Decision `0033`, the analysis page and `T70` now record the
    2026-12-15 ruling (`"Header-safe ASCII only (Recommended)"`: `0x20`–`0x7E` and `0x09`
    stored uninterpreted, any other character refused `400` in the route check) and drop
    the question from `T70` step 2.
  - `M03` (medium, valid): Case 2 no longer says a consumed version keeps `O_A`.
  - `M04` (medium, valid): the closing shell-fence lint (`tickets/README.md` included) and
    closing gate are listed under `MANAGER TO RUN` below and will be quoted under their
    commit once run.
  - `M05` (medium, valid): the KIP-714 attribution and the `redisotel` tag date are removed
    from `docs/explanation/prior-art.md`; no URL changed.
  - `M06` (medium, valid): the missing second round before Stop 5 is recorded below.
  - `M07` (medium, valid): Decision `0033` credits the span-link default to OpenTelemetry
    alone.
  - `M08` to `M11` (medium, valid): `T70` reviews a committed candidate, requires full
    history, checks `T60`'s route and both tickets' frontmatter on the base, and refuses
    leftover pending claims. The full-history check is in this ticket's fence too.
  - `M12` (medium, valid): spike evidence qualified below.
  - `M13` to `M17`, `M22` to `M24`, `M26` (low, valid): `PATH` before `just initialize`;
    email autolinks in the inward-only guard; the `hyper` boundary in the header tests;
    memory and reply figures for 128-byte future versions; the SDK losses attributed to
    source reading; the spike ref fetched before it is resolved; `T68`'s recipe form; one
    positive control per file.
  - `M19`, `M20`, `M25` (low, valid): recorded in Open points and below.
  - `M18` (low, invalid): Stop 3's ruling itself sets `<fork sha>` to `b750c55`, and using
    `58b2f27` would make the guard fail, not pass.
  - `M21` (low, invalid): `docs/README.md` is in Files touched and the entry was recorded
    at step 11.
- **R1, lint and gate at `30aa77c`, before these fixes (manager-run locally):**
  `prek run shell-fences` over `T69` and `T70` exited `0`
  (`checked 2 fences across 2 in-scope files (0 done skipped)`); `just check-docs` exited
  `0` (`Validated 59 pages and 60 canonical topics.`); `just check` exited `0`, ending
  `All checks passed and the worktree is unchanged.` The command listed in step 13's entry
  above left out `tickets/README.md`. These fixes change both fences, so the final runs
  listed under `MANAGER TO RUN` below will replace these once quoted under their commit.
- **R2, the review before Stop 5 had no second round (`M06`):** that review found four valid
  HIGH findings, and its fixes (`02ee7b2`, and the `T70` draft committed at `bec5885`) went
  to Stop 5 without the further review over the fix diff that `CONVENTIONS.md` §14 asks for.
  The ticket marks no checkpoint there, so the review was additional, but the omission is
  recorded as a deviation. `T69-2` is the first review to cover those fixes.
- **R3, correction to the step 13 entry (`M25`):** Decision `0033` and `T70` do not exist at
  `5d4b9fb`. What was checked is that their statements about the base hold on that tree and
  that both files were unchanged from `bec5885` to `30aa77c`. `T70` no longer stays verbatim
  as approved at Stop 5: `T69-2` changed it, and the maintainer answered on 2026-12-15
  `"Allow the edits (Recommended)"` (and ruled `"Refuse with 400 (Recommended)"` on
  explicit `"tracestate": null` and `"Header-safe ASCII only (Recommended)"` on
  future-version `traceparent` suffix characters).
- **R4, correction to the step 4 readings (`M05`):** these statements above were not
  established by a cited primary source, and `docs/explanation/prior-art.md` governs: that
  the AMQP 1.0 Java client had observation from `v0.1.0`; the date of
  `extra/redisotel/v9.0.0` and that it introduced the tracing; that `apache/kafka` uses
  `io.opentelemetry.proto` for KIP-714 client metrics. Triage also noted that the
  `nats-server` `v2.14.0` date given above is listed as not verified on that page.
- **R5, limits of the spike's evidence (`M01`, `M12`; the branch is not changed):** at
  `46b28f1` the batch transport hop is an unlinked `PRODUCER` span that ends before the
  POST, and each `receive` span starts after the pull has returned. The spike shows that the
  hop stays apart from the stored origin and that consumer spans link the right origins. It
  does not show the batch `send` (`CLIENT`) span with links that the analysis page
  describes, nor spans that time the transport. Its `TraceContextWire` also accepts a JSON
  array and an explicit `"tracestate": null`.
- **R6, collision check with its evidence (`M20`), triage-run at `30aa77c` against
  `origin/quint-spec` `5d4b9fb`:**
  - `git ls-tree -r --name-only origin/quint-spec docs/decisions tickets` exited `0`.
    Positive control `grep -E -c '^(docs/decisions/00|tickets/T)'` over it: `85`, exit `0`.
    Filter `grep -E '^(docs/decisions/0033-|tickets/T7[01]-)'`: no output, exit `1`.
  - `git show` of `docs/manifest.yml`, `docs/decisions/README.md` and `tickets/README.md` at
    that ref exited `0` each. Positive control `grep -c -E '0027|T68'`: `1`, `3` and `1`,
    exit `0` each. Filter `grep -n -E '0033|T70|T71'`: no output, exit `1` each.
  - `0033`, `T70` and `T71` are free there. The checks at Stops 4 and 5 recorded the base
    SHA and the result, but not these commands.
- **R7, the decoder probe behind `M01` (triage-run at `30aa77c`, a throwaway program outside
  the tree, `serde 1.0.230`, `serde_json 1.0.157`, `serde_path_to_error 0.1.20`, exit `0`;
  `<tp>` is a valid 55-byte `traceparent`):**
  - The derived struct with `#[serde(deny_unknown_fields)]` accepted `["<tp>"]`,
    `["<tp>","v=x"]` and `["<tp>",null]`, and refused `[]` (`invalid length 0`) and a
    three-element array.
  - A `Deserialize` whose `Visitor` has `visit_map` and no `visit_seq` refused all five with
    `records[0].trace_context: invalid type: sequence, expected a trace_context object`, and
    still refused a missing `traceparent`, an unknown field and duplicate keys.
  - The existing batch body and row, copied field for field, accepted
    `{"records":[["p","k",1,"YQ=="]]}`. This was a decode, not a request to the service.
- **MANAGER TO RUN (at `202696c`, while `status: todo`, before round 2):**
  - `prek run shell-fences --files tickets/T69-distributed-tracing-research.md` (its count
    is `T69`'s own)
  - `prek run shell-fences --files tickets/T69-distributed-tracing-research.md tickets/T70-trace-context-propagation.md tickets/README.md`
  - `just check-docs`
  - `just check`
  - checkpoint `T69-2` round 2 over the fix diff (`M01` was a valid HIGH)

### Merge of `origin/quint-spec` (`23f2ebb`) and Checkpoint T69-2 round 2 (2026-12-15; `status: todo`)

- **Authorised exact-ref fetches and collision check (2026-12-15):**
  - `git fetch origin '+refs/heads/quint-spec:refs/remotes/origin/quint-spec'` exited `0`
    (`origin/quint-spec` moved from `5d4b9fb` to `23f2ebb` /
    `23f2ebb9f2f1ea84ee41b9aebbcc610480f40e45`).
  - `git fetch origin '+refs/heads/spike/t69-trace-propagation:refs/remotes/origin/spike/t69-trace-propagation'`
    exited `0` (`origin/spike/t69-trace-propagation` remains at `46b28f1` /
    `46b28f1a0420888a6dcb4c06c725b4b7120fc622`).
  - Re-checked collisions on `origin/quint-spec` (`23f2ebb`): `0033`, `T70` and `T71` stay
    **free** (`git ls-tree` over `docs/decisions` and `tickets`, and `git show` over
    `docs/manifest.yml`, `docs/decisions/README.md` and `tickets/README.md` return zero
    hits for `0033`, `T70` or `T71`).
- **Merge commit `0d205a7` (`origin/quint-spec` `23f2ebb` into
  `ticket/t69-distributed-tracing-research`; no rebase, no force-push):**
  - `docs/explanation/prior-art.md` and `tickets/README.md` (`T56` updated to `done`)
    auto-merged cleanly.
  - Resolved merge conflicts in `docs/decisions/README.md` (keeping both `Decision 0028`
    and `Decision 0033` in the table and under `## The numbering`, with
    `The next decision is 0036`) and `docs/manifest.yml` (keeping both `0028` and `0033`,
    `60` pages, valid JSON).
  - Protected paths match `origin/quint-spec` (`23f2ebb`) byte for byte
    (`git diff --cached --quiet origin/quint-spec -- docs/specs crates quint double Cargo.toml Cargo.lock`
    exited `0`), and `git diff --no-renames --name-only origin/quint-spec...HEAD` lists
    only the 9 allowed files.
- **Moved facts from `5d4b9fb..23f2ebb` (`T47` follow-up `8137c37` PR #101 and `T56`
  `23f2ebb` PR #97) reconciled:**
  - **`T56` (`done`, Decision `0028`):** landed
    `docs/decisions/0028-ci-quint-exempt-paths.md`, `scripts/ci_quint_exempt.py`,
    `scripts/quint-exempt-paths.txt`, `scripts/tests/test_ci_quint_exempt.py`,
    `just ci-changes` and gate 22 `just test-ci-changes` (`just check` now has 23 gates).
    CI's `changes` job skips `quint-part` and `quint` on a `pull_request` only when every
    changed path is listed on `scripts/quint-exempt-paths.txt` (so `T69`'s PR skips
    Quint, whereas `T70` edits `quint/` and runs all Quint legs; under Decision `0028`'s
    maintenance rule, any change making a Quint job read an exempt path removes it from
    `scripts/quint-exempt-paths.txt` and updates `scripts/tests/test_ci_quint_exempt.py`
    together).
  - **Quint mutant sharding (`QM17`, landed in `T56`):** `quint/verify.txt` now carries
    `pachinko_walk mutant-shards=3` alongside `max-steps=5` and `pass-shards=22`, moving
    `.github/workflows/ci.yml`'s `quint-part` matrix from `24` to `26` legs (`22` pass
    shards, `1` witnesses, `3` mutant shards); changing either `pass-shards` or
    `mutant-shards` updates `.github/workflows/ci.yml` in the same ticket.
  - **`T67` and `T68` unblocked:** both (`depends_on: [T56]`, `status: todo` at `23f2ebb`)
    are now unblocked; `T70` re-checks both at step 1 if either lands before pickup.
  - **Decisions numbering and manifest:** `docs/decisions/README.md` adds `Decision 0028`
    and advances the next free decision number to `0036` (`0029` and `0032` stay free);
    `docs/manifest.yml` lists `60` pages.
  - **`T47` follow-up (`8137c37`, PR #101):** updated trigger signatures in
    `quint/pachinko.qnt`, five `quint/mutants/*.patch` files,
    `double/tests/test_coverage.py` and `docs/explanation/prior-art.md` to pass `queue`
    (`Publish(queue, pocket_key, record_key, rank, payload)`).
  - **Pages reconciled:** updated `tickets/T70-trace-context-propagation.md` (`What exists
    today`, `Open details` item 3, `The other tickets`, `Risks`, `Files touched`, steps
    1–3, `Acceptance criteria` and `Open points`); confirmed
    `docs/decisions/0033-distributed-tracing-context-propagation.md`,
    `docs/explanation/distributed-tracing.md` and `docs/explanation/prior-art.md` (which
    auto-merged `T47` follow-up's trigger update) hold no stale claims from
    `5d4b9fb..23f2ebb`, and zero outward URLs in `docs/explanation/prior-art.md` changed
    since `58b2f27`.
- **Checkpoint `T69-2` adversarial review (round 2, at `202696c`):**
  - **Harness, models and triage:** four read-only reviews over `202696c` by **Codex Sol**
    (`gpt-6.2-sol`) and **Codex Astra** (`gpt-6-astra`), both lenses each; manager inline
    triage against the tree.
  - **Counts and status:** all four reviewers confirm **`M01` is fixed**; **`0` new HIGH**
    findings; both `CONVENTIONS.md` §14 review rounds are now used, so no third round runs.
    Eight inline-triage items (`M04/B08` and `B01`–`B07`), all `8` valid: `7` applied
    directly (`M04/B08`, `B01`–`B05`, `B07`) and `1` recorded in `## Open points` (`B06`).
  - **Maintainer rulings of 2026-12-15:** all three (`"Allow the edits (Recommended)"` for
    Part C, `"Refuse with 400 (Recommended)"` for explicit `"tracestate": null`, and
    `"Header-safe ASCII only (Recommended)"` for future-version `traceparent` suffix
    characters) are quoted verbatim in the round-1 section above.
  - **Per-item actions:**
    - `M04/B08` (valid, applied in `T69`): rewrote the two premature `"quoted below"`
      claims in the round-1 section so closing lint and gate results are listed only under
      `MANAGER TO RUN` until run and quoted under their commit.
    - `B01` (valid, applied in `T70`): Step 0 sets and exports `T70_BASE`; every shell use
      in Step 0, Step 7, Acceptance and Verification is written `"${T70_BASE:?}"`; Step 7's
      `T70-3` spike provenance review requires `git diff "${T70_BASE:?}...HEAD"` to be
      non-empty before comparing against the spike range.
    - `B02` (valid, applied in `T70`): named existing positional JSON array acceptance on
      derived request structs (`PublishBody`, `BatchBody`, `BatchRow` and sibling request
      structs — today's service behaviour, not `T69`'s to change) as Open detail item 5 to
      settle with the maintainer at `T70`'s Stop 1 (Step 2), and required that a positional
      array `PUT` body or `POST /records` batch row cannot set `trace_context` (map-only
      decoder or explicit rejection, with rejection tests on both `PUT` and
      `POST /records`).
    - `B03/M10a` (valid, applied in `T70`): replaced the `"/records/{*name}"` path-string
      grep with behavioural verification of `T60`'s `PUT` route — requiring `T60`'s own
      multi-segment `PUT` HTTP test (`T60_PUT_TEST`) to exist on `"${T70_BASE:?}"` and pass
      (`1 passed`) via `cargo test --locked -p pachinko --all-features --test http -- --exact "${T60_PUT_TEST:?}"`,
      keeping the strict frontmatter `status: done` check beside it.
    - `B04/M11` (valid, applied in `T70`): extended `T70`'s landed-docs guard (and Step 6
      instructions) to also catch `cannot attach trace fields outside .payload.` in
      `docs/explanation/distributed-tracing.md` and `waits on .T60.` in
      `docs/decisions/0033-distributed-tracing-context-propagation.md`.
    - `B05/M10b` (valid, applied in `T70`): hardened `frontmatter_status()` in `T70`
      Verification to require line 1 `---`, a closing `---`, a single `status:` key with
      horizontal whitespace after `:`, and a status value of exact `done`.
    - `B06` (valid, recorded in `T69` `## Open points`; guard intentionally not widened):
      recorded that `T69`'s Verification inward-only guard misses bare email autolinks and
      Markdown links split across lines, and confirmed by direct inspection by eye of
      `docs/explanation/distributed-tracing.md` that neither exists on the page today.
    - `B07` (valid, applied in Decision `0033` and `T70`): refined the
      `opentelemetry_sdk 0.31.0` vendor-state loss note so it states accurately that the
      pinned SDK drops all vendor state only when `tracestate` parsing returns an error,
      while a trailing empty member (`"v=x,"`) is tolerated and `v=x` is kept.
- **Status and `MANAGER TO RUN` (at this commit, while `status: todo`, before setting
  `done`):**
  - `status:` remains **`todo`** in `tickets/T69-distributed-tracing-research.md`,
    `tickets/T70-trace-context-propagation.md` and `tickets/README.md`.
  - `prek run shell-fences --files tickets/T69-distributed-tracing-research.md`
  - `prek run shell-fences --files tickets/T69-distributed-tracing-research.md tickets/T70-trace-context-propagation.md tickets/README.md`
  - `just check-docs`
  - `just check`
  - Once the manager returns the passing outputs, quote them under their commit, set
    `status: done` in `tickets/T69-distributed-tracing-research.md` and `tickets/README.md`,
    and push the final commit.

### Final gate (at `742cbfc`, 2026-12-15; `status: done`)

Manager-run locally on 2026-12-15 at `742cbfc` (`origin/quint-spec` = `23f2ebb` is an
ancestor):

- `prek run shell-fences --files tickets/T69-distributed-tracing-research.md tickets/T70-trace-context-propagation.md tickets/README.md --verbose`:
  exit `0`, `"shell-fences: checked 4 fences across 3 in-scope files (0 done skipped)"`.
- `just check-docs`: exit `0`, `"Validated 60 pages and 61 canonical topics."`.
- `just check`: exit `0`, last line `"All checks passed and the worktree is unchanged."`.
- `git status --short --untracked-files=all`: empty.
- `git diff --no-renames --name-only origin/quint-spec...HEAD`: lists exactly the nine
  allowed files (`docs/README.md`,
  `docs/decisions/0033-distributed-tracing-context-propagation.md`,
  `docs/decisions/README.md`, `docs/explanation/distributed-tracing.md`,
  `docs/explanation/prior-art.md`, `docs/manifest.yml`, `tickets/README.md`,
  `tickets/T69-distributed-tracing-research.md`,
  `tickets/T70-trace-context-propagation.md`).
- **Running-service confirmation of positional JSON arrays (manager, 2026-12-15,
  `target/debug/pachinko`):** confirmed on the running service that `POST /records`
  accepts positional JSON arrays — for example, body `[[["p","k3",1,"YQ=="]]]` answers
  `200 {"outcomes":["new_key"]}`. This predates `T69` and is out of its scope; it goes to
  the maintainer as a possible separate ticket.
- **Closure:** set `status: done` in `tickets/T69-distributed-tracing-research.md` and
  `tickets/README.md` with no other change.

### Scope change by the maintainer (2026-12-15; `status: done`)

On 2026-12-15, answering "Merge PR #106?" in the question dialog, the maintainer cut `T69`
back to its research results and requested a review ticket (`T71`):

> "I'll review it first. I can go ahead and tell you that you should remove the the decisions
> and the explanations, and really just keep this limited to research results, and that's
> pretty much it. You can leave the follow-up ticket, and you can also create another ticket
> to review and consider what we want to do with the research results, but that's about it."

- **Authorised exact-ref fetches and merge of `origin/quint-spec` (`9fd59fc`, commit
  `c1553e4`; no rebase, no force-push):**
  - `git fetch origin '+refs/heads/quint-spec:refs/remotes/origin/quint-spec'` exited `0`
    (`origin/quint-spec` moved from `23f2ebb` to `9fd59fc` /
    `9fd59fc2ea0d539300681f47bf717619d8dc1d7a`).
  - `git fetch origin '+refs/heads/spike/t69-trace-propagation:refs/remotes/origin/spike/t69-trace-propagation'`
    exited `0` (`origin/spike/t69-trace-propagation` remains at `46b28f1` /
    `46b28f1a0420888a6dcb4c06c725b4b7120fc622`).
  - Collision check on `origin/quint-spec` (`9fd59fc`): `T70` and `T71` are free in both
    the tree (`tickets/`) and `tickets/README.md`.
  - **Moved facts from `23f2ebb..9fd59fc` reconciled:**
    - `T52` (`01968dc`, PR #104, now `done`): landed named refusals and their order
      (Decision `0025`), lease actions by `lease_id`, `S115` in
      `docs/reference/testing.md`, four `t52-*` Quint mutants and `double/` split refusals.
    - `T36` (`9fd59fc`, PR #105, now `done`): landed `scripts/diagrams.py --check`, wired
      into `just check-docs` and `prek`.
    - Updated `tickets/T70-trace-context-propagation.md` (`What exists today` and
      `The other tickets`) to `9fd59fc` (`T52` and `T36` `done`, catalog up to `S115`).
- **What was withdrawn, restored, kept and added:**
  - **Removed:** `docs/decisions/0033-distributed-tracing-context-propagation.md` and
    `docs/explanation/distributed-tracing.md`. Both withdrawn files remain preserved in
    git history at commit `1bdc169` and are readable with
    `git show 1bdc169:docs/decisions/0033-distributed-tracing-context-propagation.md` and
    `git show 1bdc169:docs/explanation/distributed-tracing.md`.
  - **Restored to `origin/quint-spec` (`9fd59fc`) exact text:** `docs/README.md`,
    `docs/manifest.yml` and `docs/decisions/README.md` (preserving the base's own line
    reserving `0033` for `T69` in `docs/decisions/README.md`).
  - **Kept (`docs/explanation/prior-art.md`):** kept the entire primary-source survey
    (every row, count, grade, date, URL and limit unchanged), removing only its two links
    to `distributed-tracing.md` (in the section introduction and under `Related pages`).
  - **Added (`tickets/T71-review-tracing-research.md`):** size `S`, `status: todo`,
    `depends_on: [T69]`, `branch: ticket/t71-review-tracing-research`, to review the
    research results, `T69`'s hand-back, `spike/t69-trace-propagation` (`46b28f1`), the
    withdrawn files at `1bdc169` and the draft `T70`, and decide what (if anything) to do
    with them.
  - **Updated (`tickets/T70-trace-context-propagation.md`):** marked as a draft on hold
    with `depends_on: [T60, T71]`, updated title, `Context`, the draft contract section
    and base checks (requiring `T71` `done`, decision `0033` and
    `docs/explanation/distributed-tracing.md` on `"${T70_BASE:?}"`), leaving the rest of
    its design, steps and tests intact.
  - **Updated (`tickets/README.md`):** kept `T69` `done`, updated `T70`'s title and
    dependencies (`T60, T71`), added `T71`, updated the dependency prose and graph
    (`T69 ── T71 ── T70` and `T60 ── T70`), and removed `"T71 is unused"` and decision
    `0033` ruling wording.
- **Standing of Stop 4 and 2026-12-15 design answers:** the Stop 4 (2026-12-12) and
  follow-up wire (2026-12-15) answers remain recorded above as given and are now **input to
  `T71`**, not settled decisions.
- **Final five-file diff against `origin/quint-spec` (`9fd59fc`):**
  1. `docs/explanation/prior-art.md`
  2. `tickets/README.md`
  3. `tickets/T69-distributed-tracing-research.md`
  4. `tickets/T70-trace-context-propagation.md`
  5. `tickets/T71-review-tracing-research.md`
- **Plan delta (2026-12-15, Verification):** at the maintainer's scope-change instruction,
  dropped the checks in `## Verification` for `docs/explanation/distributed-tracing.md`,
  `docs/manifest.yml`, `docs/README.md` and Decision `0033`, kept the protected-path,
  `prior-art.md` survey, spike and follow-up checks, added an absence check for both
  withdrawn files, and narrowed the allowlist to the five files above. `status:` stays
  `done` here and in `tickets/README.md`.
- **Scope gate (manager, at `429b2de`, 2026-12-15, `origin/quint-spec` = `9fd59fc`):**
  - `prek run shell-fences --files tickets/T70-trace-context-propagation.md tickets/T71-review-tracing-research.md tickets/README.md --verbose`:
    `shell-fences: checked 4 fences across 3 in-scope files (0 done skipped)`.
  - `just check-docs` exit 0, `Validated 58 pages and 59 canonical topics.`
  - `## Verification` as revised above, with `fork_sha` `b750c55`, `tested_spike_sha`
    `46b28f1` and `followup_files` `T70` and `T71`: `verification aggregate: exit 0`. It
    includes `just check`, whose last line was
    `All checks passed and the worktree is unchanged.`
- **Review of the scope cut (2026-12-15, Codex Astra `gpt-6-astra`, read-only, one pass over
  `1bdc169..429b2de` and the five files):** 3 medium, 1 low, triaged inline by the manager,
  all valid and fixed: `T71` did not require its base to be merged or check it; `T71` step
  6 presumed both withdrawn documents return; `T69`'s Open points and one `T70` risk still
  spoke of rulings recorded in decision `0033`; `T71`'s fence lint could pass with nothing
  checked. No second pass ran over these fixes.
