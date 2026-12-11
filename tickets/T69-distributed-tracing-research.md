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
      the pull, the owner skips it and grants no lease (`crates/pachinko/src/actor.rs`),
      so the lease read answers `204` (as it also does once a lease has ended,
      `docs/reference/http-api.md`).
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
programmatic assertions on trace IDs, parent IDs and links, a distinct supersede/redelivery
context and a no-context control, with its reproducible command and output recorded in the
hand-back headed by `<tested spike sha>`. The maintainer has been given the research, the
recommendation page and the spike output, has ruled on the options, and the ruling is
quoted and dated in the hand-back (with conditional decision `0033` written only if asked
at Stop 4 and follow-up tickets `T70`/`T71` committed only after Stop 5 approval). On the
ticket branch, neither the net diff nor any per-parent commit diff in
`origin/quint-spec..HEAD` touches `docs/specs/`, `crates/`, `quint/`, `double/`,
`Cargo.toml` or `Cargo.lock`.

## Non-goals

- No change under `crates/`, `docs/specs/`, `quint/` or `double/` on the ticket branch, in
  the net diff or in any commit (merge commits included) on `origin/quint-spec..HEAD`.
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
          task handled the pull, no lease was granted (`crates/pachinko/src/actor.rs`) and
          the lease read answers `204`;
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
     - a **distinct publish context** for the supersede or redelivery case;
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
      distinct-context supersede or redelivery case, and a no-context control using the
      approved in-memory or stdout exporter;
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
      1. which option (A, B, C, D or another — and under D, service-only spans driven by
         pure outcomes vs a `libpachinko` effect trait);
      2. if B, C or D, the attachment point (pocket, record slot or version of a record)
         and shed retention on `SupersededRecord` and `DeadLetter` (with `T39`'s read-only
         listing);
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
      `http:`/`https:`/`mailto:` text; neither the net diff nor any per-parent commit diff
      in `origin/quint-spec..HEAD` touched `docs/specs/`, `crates/`, `quint/`, `double/`,
      `Cargo.toml` or `Cargo.lock`; the spike added no effect trait or telemetry call to
      `libpachinko`, was committed clean before testing, and proved end-to-end propagation;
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
  span links across publish -> pull -> ack, a distinct-context supersede or redelivery
  case, and a no-context control via an in-memory or stdout exporter, and its reproducible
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
- Neither `git diff --no-renames --name-only origin/quint-spec...HEAD` nor
  `git log -m --name-only --format= origin/quint-spec..HEAD` touches any path under
  `docs/specs/`, `crates/`, `quint/`, `double/`, `Cargo.toml` or `Cargo.lock`, and no path
  outside Files touched for the branch taken appears in the diff.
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
authorisation; `just check` itself runs strictly offline. Fill `fork_sha` and
`tested_spike_sha` from the hand-back, set `spike_pushed=no` only if the maintainer
declined pushing the spike branch at Stop 3 (quoted in the hand-back), set `decision_0033`
and `followup_files` for the branch taken, update `expected_standards` / `expected_systems`
if Stop 1 added or dropped any item, use step 5's heading if different, and quote every
value used.

```bash
set -o pipefail
fail=0
base=origin/quint-spec
# Values filled from the hand-back before running:
# - fork_sha: Stop 2 ticket head from which spike/t69-trace-propagation was cut
# - tested_spike_sha: clean tested commit SHA of spike/t69-trace-propagation
# - spike_pushed: 'yes' if Stop 3 authorised pushing spike/t69-trace-propagation,
#   or 'no' if Stop 3 declined the spike push (recorded in the hand-back)
# - decision_0033: e.g. 'docs/decisions/0033-slug.md' if Stop 4 asked for 0033 now, else ''
# - followup_files: e.g. ('tickets/T70-slug.md') if approved at Stop 5, else ()
fork_sha='<fork-sha>'
tested_spike_sha='<tested-spike-sha>'
spike_pushed=yes
decision_0033=''
followup_files=()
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
  ai_tmp/t69-allowed.txt \
  ai_tmp/t69-spike-commits.txt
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
  awk -F'|' -v expected="$entry" '/^\|/ && NF >= 3 { cell = $2; gsub(/^[[:space:]]+|[[:space:]]+$/, "", cell); if (cell == expected) count++ } END { print count + 0; exit (count > 0 ? 0 : 1) }' \
    ai_tmp/t69-prior-art-section.txt
  entry_rc=$?; echo "standard [${entry}]: exit $entry_rc"
  if [ "$entry_rc" -ne 0 ]; then fail=1; fi
done
for entry in "${expected_systems[@]}"; do
  awk -F'|' -v expected="$entry" '/^\|/ && NF >= 5 { cell = $2; gsub(/^[[:space:]]+|[[:space:]]+$/, "", cell); if (cell == expected && (match($0, /\([a-f]\)/) || index(tolower($0), "not verified") > 0)) count++ } END { print count + 0; exit (count > 0 ? 0 : 1) }' \
    ai_tmp/t69-prior-art-section.txt
  entry_rc=$?; echo "system [${entry}]: exit $entry_rc"
  if [ "$entry_rc" -ne 0 ]; then fail=1; fi
done

# New recommendation page exists, is in the diff, is structurally registered, and is strictly inward-only.
if test -f docs/explanation/distributed-tracing.md; then echo "distributed-tracing exists: exit 0"; else echo "distributed-tracing exists: exit 1"; fail=1; fi
grep -F -x -c 'docs/explanation/distributed-tracing.md' ai_tmp/t69-names.txt; rc=$?; echo "diff names distributed-tracing: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
grep -E -c '"path":[[:space:]]*"explanation/distributed-tracing\.md"' docs/manifest.yml; rc=$?; echo "manifest row: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
grep -F -c '](explanation/distributed-tracing.md)' docs/README.md; rc=$?; echo "docs README link: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
scheme_hits=$(grep -n -i -E '\]\([a-z][a-z0-9+.-]*:' docs/explanation/distributed-tracing.md)
scheme_rc=$?
printf '%s\n' "$scheme_hits"
if [ "$scheme_rc" -eq 1 ] && [ -z "$scheme_hits" ]; then echo "inward-only URI-scheme guard: exit 0"; else echo "inward-only URI-scheme guard: exit 1 (rc=$scheme_rc)"; fail=1; fi
bare_hits=$(grep -n -i -E '(https?|mailto):' docs/explanation/distributed-tracing.md)
bare_rc=$?
printf '%s\n' "$bare_hits"
if [ "$bare_rc" -eq 1 ] && [ -z "$bare_hits" ]; then echo "inward-only bare-scheme guard: exit 0"; else echo "inward-only bare-scheme guard: exit 1 (rc=$bare_rc)"; fail=1; fi

# Protected-path checks: neither the net diff nor any per-parent commit diff (including merges)
# in origin/quint-spec..HEAD touched a protected path.
git diff --no-renames --name-only "${base}...HEAD" -- docs/specs crates quint double Cargo.toml Cargo.lock >| ai_tmp/t69-protected-diff.txt
protected_diff_rc=$?; echo "protected net diff: exit $protected_diff_rc"
if [ "$protected_diff_rc" -eq 0 ] && [ ! -s ai_tmp/t69-protected-diff.txt ]; then echo "protected net empty: exit 0"; else echo "protected net empty: exit 1"; fail=1; fi
git log -m --name-only --format= "${base}..HEAD" -- docs/specs crates quint double Cargo.toml Cargo.lock >| ai_tmp/t69-protected-commits.txt
protected_log_rc=$?; echo "protected commit log (-m): exit $protected_log_rc"
if [ "$protected_log_rc" -eq 0 ] && [ ! -s ai_tmp/t69-protected-commits.txt ]; then echo "protected commits empty: exit 0"; else echo "protected commits empty: exit 1"; fail=1; fi

# Conditional deliverables exist and are structurally registered when requested, and every changed path is allowed.
{
  printf '%s\n' \
    'docs/explanation/prior-art.md' \
    'docs/explanation/distributed-tracing.md' \
    'docs/manifest.yml' \
    'docs/README.md' \
    'tickets/README.md' \
    'tickets/T69-distributed-tracing-research.md'
  if [ -n "$decision_0033" ]; then
    printf '%s\n' 'docs/decisions/README.md' "$decision_0033"
  fi
  for followup_file in "${followup_files[@]}"; do
    printf '%s\n' "$followup_file"
  done
} >| ai_tmp/t69-allowed.txt
allowed_rc=$?; echo "write allowed list: exit $allowed_rc"
if [ "$allowed_rc" -ne 0 ] || [ ! -s ai_tmp/t69-allowed.txt ]; then fail=1; fi
if [ -n "$decision_0033" ]; then
  if test -f "$decision_0033"; then echo "decision 0033 exists: exit 0"; else echo "decision 0033 exists: exit 1"; fail=1; fi
  decision_path=${decision_0033#docs/}
  decision_path_regex=${decision_path//./\\.}
  decision_base=${decision_0033##*/}
  grep -E -c "\"path\":[[:space:]]*\"${decision_path_regex}\"" docs/manifest.yml; rc=$?; echo "decision 0033 manifest: exit $rc"
  if [ "$rc" -ne 0 ]; then fail=1; fi
  grep -F -c -- "](${decision_base})" docs/decisions/README.md; rc=$?; echo "decision 0033 index link: exit $rc"
  if [ "$rc" -ne 0 ]; then fail=1; fi
fi
for followup_file in "${followup_files[@]}"; do
  if test -f "$followup_file"; then echo "${followup_file} exists: exit 0"; else echo "${followup_file} exists: exit 1"; fail=1; fi
  followup_base=${followup_file##*/}
  followup_id=${followup_base%%-*}
  awk -F'|' -v id="$followup_id" -v file="$followup_base" '/^\|/ && NF >= 4 { first_cell = $2; gsub(/^[[:space:]]+|[[:space:]]+$/, "", first_cell); if (first_cell == id && index($4, file) > 0) count++ } END { print count + 0; exit (count > 0 ? 0 : 1) }' \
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
fork_full=$(git rev-parse --verify "${fork_sha}^{commit}")
fork_rc=$?
tested_full=$(git rev-parse --verify "${tested_spike_sha}^{commit}")
tested_rc=$?
printf 'fork_sha=%s (exit %s) tested_spike_sha=%s (exit %s)\n' "$fork_full" "$fork_rc" "$tested_full" "$tested_rc"
if [ "$fork_rc" -ne 0 ] || [ -z "$fork_full" ] || [ "$tested_rc" -ne 0 ] || [ -z "$tested_full" ]; then fail=1; fi
if [ "$spike_pushed" = yes ]; then
  git fetch origin '+refs/heads/spike/t69-trace-propagation:refs/remotes/origin/spike/t69-trace-propagation'
  fetch_spike_rc=$?; echo "git fetch spike ref: exit $fetch_spike_rc"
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
  echo "spike remote checks skipped: push declined at Stop 3 (quoted in hand-back)"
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

just check; rc=$?; echo "just check: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
status_out=$(git status --short --untracked-files=all)
status_rc=$?
if [ "$status_rc" -eq 0 ] && [ -z "$status_out" ]; then echo "worktree clean: exit 0"; else echo "worktree clean: exit 1"; fail=1; fi
echo "verification aggregate: exit $fail"
exit "$fail"
```

## Open points

- **Attachment point (pocket vs record slot vs one version of a record) and shed retention
  (`SupersededRecord` and `DeadLetter`, alongside `T39`'s read-only operator listing):**
  put to the maintainer at Stop 1 (step 3) and ruled at Stop 4 (step 11).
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
- **Ordering against in-flight tickets `T48`, `T51`, `T52` and `T60`:** none has merged on
  `origin/quint-spec` at `6778e9b`; any follow-up ticket orders itself against whichever
  are still open at Stop 4 / Stop 5.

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
  worktree changed.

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
  with an empty-body `400 Bad Request` before any `axum` handler runs — distinct from
  pachinko's JSON `400 bad_request` refusal for an HTTP-valid header carrying a
  W3C-invalid value.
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
