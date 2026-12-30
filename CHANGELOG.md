# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Each crate has its own unreleased section and versions. Release headings name the crate
and version, dated on the UTC day its tag is pushed. The release process is described in
[Maintenance](docs/operations/maintenance.md#cut-a-release).

## libpachinko [Unreleased][libpachinko-unreleased]

### Changed

- BREAKING: record-name validation, `PublishError::InvalidRecordName`,
  `PublishError::EqualRank::pocket_key` and `pocket_key` on `Queue::ack` and
  `Queue::nack` follow decision 0030 and `tickets/T60-record-names-and-put-route.md`.
  `validate_record_name(pocket_key, record_key)`, `validate_pocket_key(pocket_key)`,
  `RecordNameError` and `MAX_RECORD_NAME_BYTES` (`1_024`) are exported at the crate root; `PocketKey::new` and
  `RecordKey::new` remain infallible so `ack` and `nack` preserve `LeaseActionRefusals`
  order. `Queue::publish` validates `(pocket_key, record_key)` before `EqualRank` and
  before reading the clock, returning `PublishError::InvalidRecordName { pocket_key,
  record_key }`; `PublishError::EqualRank` gains `pocket_key`. `Queue::ack` and
  `Queue::nack` take `&PocketKey` before `&RecordKey`, checking `pocket_key` after
  `LeaseNotActive` and `LeaseNotYours` and carrying `pocket_key` beside `record_key` on
  `LeaseActionError::RecordNotHeld` and `LeaseActionError::MarkConflict` (formatted with
  the two keys quoted separately, never joined with `/`). `docs/specs/pachinko.allium`
  adds `valid_record_name`, `valid_pocket_key` (with its `(p, k)` valid implies `(p, "x")`
  valid assumption, property-tested over long and multi-byte keys in `crates/libpachinko`
  and `double/`), four entity invariants (`48` invariants total), `InvalidRecordName`
  between `RankOutOfRange` and `EqualRank` in `PublishRefusals`, and `pocket_key` on `Ack`
  and `Nack`; `quint/pachinko.qnt` (and `quint/mutants/`) models any lawful validity
  relation via a rigid `validNames` variable (`pocketKeys = Set("a", "a/b", "x")`,
  `recordKeys = Set("x", "a", "k")`), adds `InvalidRecordName` to `Answer`,
  `UnansweredStepChangesNothing` and `publishRefusal`, appends four properties
  (`PublishRefusals_InvalidRecordName`, `PocketKeyValid`, `RecordNameValid` and
  `SupersededRecordNameValid`, bringing the model to `51` properties and `11` witnesses),
  and adds nine `t60` mutants beside eight re-cut patches (`42` mutants in `4` shards of
  `11`, `11`, `10` and `10`; `76` runs and `1` receipt whole, `97` runs and `27` receipts
  in the CI join; decision 0022); the Python double (`double/`) matches; `S020` round-trips
  valid multi-segment Unicode keys without normalisation, and `S116` and `S117` raise the
  catalog to `115` scenarios.
- Refusals follow decision 0025 and `tickets/T52-refusals.md` (no public API, variant,
  field, message or behaviour changes in `libpachinko`). `docs/specs/pachinko.allium`
  changes the seven lease rules (`AckMarksRecord`, `AckRepeats`, `NackMarksRecord`,
  `NackRepeats`, `Renew`, `ReleaseRequeuesPocket`, `ReleaseIdlesEmptyPocket`) to take
  `lease_id: Integer` with `let lease = Lease{id: lease_id}` followed directly by
  `requires: exists lease`, moves the four actions in `surface Consuming`'s `provides`
  block outside the active-leases loop, adds `EqualRank` after `RankOutOfRange` in
  `@guarantee PublishRefusals` on `Publishing`, and adds `@guarantee LeaseActionRefusals`
  on `Consuming` (`LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict`,
  each carrying only its name and the arguments that identify what it refused).
  `quint/pachinko.qnt` (and `quint/mutants/`) moves `Batch`, `Released` and `release` to
  `lease_id`, adds `RankOutOfRange`, `EqualRank`, `LeaseNotActive` and `LeaseNotYours` to
  `Answer` with three new refusal properties, one strengthened
  (`PublishRefusals_RankOutOfRange`) and a narrowed `UnansweredStepChangesNothing`, and
  adds four refusal mutants beside two re-cut mutants (`47` properties, `32` mutants;
  decision 0022). The Python double (`double/`) splits `LeaseFenced` into `LeaseNotActive`
  and `LeaseNotYours`, renames `EqualRankRefused` to `EqualRank`, and removes the standing
  mark from `MarkConflict`'s fields and message. Library doc comments cite
  `PublishRefusals` and `LeaseActionRefusals` instead of "the order of the rules'
  `requires`", `rule-failure` obligation tags for the seven lease rules move to the 37 ids
  `just plan-spec pachinko` prints, and new catalog row `S115` pins an id never issued
  across all four lease actions (`113` catalog scenarios total).
- BREAKING: trigger answers follow decision 0025 and `tickets/T51-answers.md`.
  `Queue::ack` and `Queue::nack` return `Result<Timestamp, LeaseActionError>`, the
  lease's `expires_at` (`at + lease_ttl`, where `at` is the later of the clock and the
  queue's latest time; a repeat may answer the same `expires_at` in the same millisecond
  or with the clock behind `latest`), for a first mark and a repeat alike (`SettleOutcome`
  is removed). `Queue::release` returns `Result<(PocketFate, LeaseId), LeaseActionError>`,
  wrapping a private `release_lease`, leaving the ended `Lease` unreturned while
  `TickReport::lapsed` keeps lapsed `Lease`s and `LeaseStatus::Released` stays public.
  `docs/specs/pachinko.allium` declares `enum PublishOutcome` and `enum PocketFate`
  (`Enumerations`, qualified as `PublishOutcome.<v>` and `PocketFate.<v>`), adds
  `expires_at: Timestamp` to `Batch`, and states the twelve answer-carrying `ensures`
  clauses (`PublishIntoNewPocket`, `PublishNewKey`, `Supersede`,
  `DeferBehindHeldVersion`, `DropStalePublish`, `AckMarksRecord`, `AckRepeats`,
  `NackMarksRecord`, `NackRepeats`, `Renew`, `ReleaseRequeuesPocket`,
  `ReleaseIdlesEmptyPocket`). `quint/pachinko.qnt` (and `quint/mutants/`) carries
  `Published` (`PublishIntoNewPocket`, `PublishNewKey`, `Supersede`, `DropStalePublish`)
  and `Released` (`ReleaseRequeuesPocket`) for the rules it models, while `Marked`,
  `Renewed`, `DeferBehindHeldVersion`, the idle release (`ReleaseIdlesEmptyPocket`), and
  `Batch.expires_at` are not yet modelled (`QM06`/`QM07`/`QM09`); the Python double
  aligns on all twelve answers and `Batch.expires_at`. Two new catalog scenarios pin
  the revive corners, each answering `NewKey` (`S108` and `S109`; 107 scenarios total, 109 with T46's `S110` and `S111`).
- BREAKING: a pull with `limit < 1` by a consumer with no active lease claims no pocket,
  draws no lease id, reads no clock (leaving `Queue::latest` unchanged) and returns
  `PullOutcome::NothingClaimed` whether or not a pocket is queued (decision 0025 and
  `tickets/T46-no-claim-without-records.md`). Inside a held lease, `PullWithinLease` is
  unchanged: a limit below 1 still extends the lease and returns an empty `Batch`. The
  specification adds `requires: limit >= 1` to `PullClaimsFrontPocket` and
  `PullFindsNoPocket`, adds `rule PullClaimsNothing` (`ensures: NothingClaimed(consumer)`),
  rewords `OldestFirst`, updates catalog rows `S031` and `S032` and adds `S110` and
  `S111` (109 scenarios total).
- BREAKING: `ConfigError` replaces `MaxConsecutiveExpiriesZero` and `MaxPullBatchZero`
  with the single variant `ConfigError::ConfigRefused(ConfigViolations)`, reporting every
  broken configuration bound in the specification's declared order (`ConfigBound`:
  `ExpiryLimitPositive`, `PullBatchPositive`, `LeaseTtlNonNegative`,
  `SupersededTtlNonNegative`, `DeadLetterTtlNonNegative`) via `ConfigViolations::bounds()`
  and formatting as `"the config breaks <bounds>"` (decision 0025 and
  `tickets/T47-start-rule-and-config-bounds.md`). `ConfigBuilder`, `ConfigBound` and
  `ConfigViolations` are exported at the crate root; `Config::check` and
  `ConfigBuilder::build` share one `const`-checked construction path. Negative TTLs remain
  excluded by type (`Duration`) in the Rust library.
- The specification (`docs/specs/pachinko.allium`) adds `rule StartDeployment` on a new
  `surface Deployment` (`provides: Start()`, `@guarantee StartRefusals`), removes
  `given { queue: Queue }`, adds `context queue: Queue` to `Publishing`, `Consuming` and
  `Timekeeping` (and `Pocket.queue` for temporal rules), scopes the five config invariants
  to `Queues.count > 0 implies config.<bound>`, and fixes fresh-start initial values at
  `next_position: 0`, `latest: earliest_timestamp()` (a floor with no clock read at start)
  and `last_lease_id: 0` (`33` rules, `4` surfaces, `44` invariants, `112` catalog
  scenarios with new `S113` and `S114`). The Quint model (`quint/pachinko.qnt`) requires
  `max_pull_batch >= 1` in `init`, drops `firstPosition` for `0`, and retargets
  `quint/mutants/qm05-zero-pull-batch.patch` to both set `max_pull_batch = 0` and drop
  that guard from `init` (decision 0022).
- BREAKING: lease ids move to strictly rising RFC 9562 version 7 UUIDs (decision 0025
  and `tickets/T50-lease-id.md`). `LeaseId` prints and parses strictly as a 36-character
  hyphenated lower-case UUID (`8-4-4-4-12`), gains `LeaseId::is_uuid_v7`, and replaces
  `ParseLeaseIdError::NotThirtyTwoHexDigits` with `ParseLeaseIdError::Malformed`.
  `LeaseIds::next` becomes `fn next(&self, now: Timestamp, last: LeaseId) -> Result<LeaseId, LeaseIdError>`
  (its `now` being the claim's held time `at = max(clock.now(), queue.latest)`, its `granted_at`).
  `lease_ids::next_uuid_v7` implements the shared pure 74-bit `+1` counter and stepping
  rule; `CountingLeaseIds` becomes a stateless zero-seeded UUIDv7 source over it.
  `LeaseIdError` replaces `StillActive` with `NotAboveLast { given: LeaseId, last: LeaseId }`,
  `NotUuidV7(LeaseId)` and `TimestampOutOfRange(Timestamp)` beside `Exhausted`.
  `Queue` records `last_lease_id` (from `0`), reads the clock once on a claiming pull
  without advancing `latest` on failure, and checks `id > last_lease_id` and
  `ver = 7, var = 0b10` before claiming; a stepped id leaves `queue.latest` alone.
- BREAKING: `LeaseView` exposes `lease_id: LeaseId` (and `LeaseView::new` takes it as
  its first argument), matching the `Consuming` surface's `exposes` clause.
- BREAKING, behind the `testing` feature: `testing::Snapshot` gains `last_lease_id: LeaseId`
  and `latest: Timestamp`.
- The specification adds `Lease.id`, `Queue.last_lease_id`, `new_lease_id(at, last)`,
  `requires: lease_id > queue.last_lease_id`, `ensures: queue.last_lease_id = lease_id`,
  `lease.id` on `Consuming`'s `exposes`, invariants `UniqueLeaseId` and
  `LeaseIdsBelowLast` (40 invariants total), and `@guarantee LeaseIdsNeverReused`, with
  four new catalog scenarios (`S104` to `S107`; 105 scenarios total).
- The specification (`docs/specs/pachinko.allium`) lands decision 0026's clock model
  and tick order (`T55`): `Queue.latest` (`Timestamp`), `Timekeeping` (`Tick()` and
  `TickMovesTimeOn`), the four `Timekeeping` guarantees (`TimeNeverDecreases`,
  `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), the five
  `...NotAfterLatest` invariants, `at` on `LeaseLapsed`, and externalized temporal
  rules (`31` rules, `17` guarantees, `38` invariants before T50).
- Refusals and clock-free outcomes leave `Queue::latest` unchanged (`EqualRank` on
  `publish`, `LeaseId` refusals on `pull`, `LeaseNotActive`/`LeaseNotYours`/`RecordNotHeld`/
  `MarkConflict`, and non-superseding `PublishIntoNewPocket`/`PublishNewKey`/
  `DeferBehindHeldVersion`). Only `Supersede`, `DropStalePublish`, `pull`, `ack`,
  `nack`, `renew`, `release`, and `tick` advance `latest` to `max(now, latest)`.
- `Queue::tick` orders equal-`expires_at` lapses in monotonic grant order (keyed by
  checked `u128` grant sequence before `LeaseId`), independent of the `LeaseIds` source.
- BREAKING: `Queue::publish` takes a `Publication` and no publisher, as
  `publish(&mut self, publication: Publication) -> Result<PublishOutcome, PublishError>`.
  Nothing registers a publisher, and `PublishError` is left with `EqualRank`.
- BREAKING: `Queue::lease_view` returns `Option<LeaseView>` and refuses nothing: `None`
  for any consumer id with no active lease, whether or not the id was ever sent before.
  A `ConsumerId` is whatever the caller sends with a pull, ack, nack, renew or release,
  and it is accepted on first use: `Queue::pull` by an id never seen before claims a
  pocket when its `limit` is 1 or more and one is queued, and a lease action by one is answered by the lease refusals alone,
  `LeaseNotActive` and then `LeaseNotYours`, with no check of the id. `PullError` is
  left with `LeaseId`. One id holds at most one active lease, so callers that send the
  same id share it, and nothing detects that. The queue's index from a consumer id to
  its lease holds an id only while that id has an active lease, and an ended lease is
  not kept. A dead letter still names the consumer that nacked it, in
  `nacked_by`, until it decays.
- The specification drops joining, by decision 0027. The rules `PublisherJoins` and
  `ConsumerJoins`, `entity Publisher`, the publisher argument of `Publish` and the
  invariants `UniquePublisherId` and `UniqueConsumerId` are gone, which leaves 30 rules
  and 33 invariants. `Consumer` is an external entity named by the id it sends,
  `OneActiveLeasePerConsumer` is stated over pairs of leases, and a new `Consuming`
  guarantee, `ConsumerIdAcceptedOnFirstUse`, says that an id is accepted the first time
  it is sent and that two workers sending one id share one lease undetected.
- The specification closes open questions 3, 4, 5 and 7 and keeps two, questions 2 and
  6. `lease_ttl` stays one fixed value; only a publish revives a parked pocket; worker
  pools and priority classes run as separate deployments; and when space must be
  reclaimed, superseded records are removed first and dead letters after them, oldest
  first, with no record removed or bounded and no publish refused. No behaviour of the
  library changes.
- The specification takes four rulings on the Python double's findings, none of which
  changes the library's behaviour. `ArrivalPositionUnoccupied` pairs two distinct
  records. A new `Consuming` guarantee, `HeldRecordsOldestFirst`, states the order the
  library already kept: the lease read lists held records smallest position first, and
  one lease end creates its superseded records and dead letters smallest held position
  first. A comment on `SupersededRecord` says `shed_at` does not order a key's versions.
  The `requires` lines that restate a selection or an invariant are labelled as such.
  The rulings that do change behaviour are tickets T40 to T47.
- BREAKING, behind the `testing` feature: `testing::PocketView::position` is
  `Option<Position>`, `Some` while the pocket is queued or leased and `None` while it is
  idle or parked. The specification declares `Pocket.position` as
  `Integer when status = queued | leased` by decision 0023, and the release or lapse that
  idles or parks a pocket clears it, where the pocket used to keep a stale position no
  rule read. The order pockets are claimed in and every record's position are unchanged.
- The crate root is the caller's interface, and one `use libpachinko::{…}` names it:
  `Queue`, `Config`, the names and values, `Timestamp`, `LeaseId`, `ParseLeaseIdError`,
  `HeldRecord`, every outcome and every error enum moved there, and `ids`, `config`,
  `error` and `queue` are private. `clock`, `lease_ids` and `records` stay public as the
  seam modules, each holding its trait and its fake or implementation: `Timestamp` left
  `clock`, `LeaseId` and `ParseLeaseIdError` left `lease_ids`, `HeldRecord` left
  `records`, `Position` moved from `ids` to `records`, and `records::memory` is private,
  so `records::MemoryRecords` is that store's one path. No old path is kept as an alias.
- The `testing` feature is one additive module, `testing`, with two `Queue` methods,
  and nothing it adds changes what the root or a seam module holds. `Snapshot`,
  `PocketView`, `PocketStatus`, `ShedReason`, `SupersededRecord` and `DeadLetter` moved
  there from `queue`, and `check_contract` from `records::contract`.
  `PocketRecords::snapshot` became `testing::InspectRecords::snapshot`, which
  `check_contract` and `Queue::snapshot` now require of a store. `TickReport` lost
  `leases_examined` and `shed_examined` to `testing::TickCost`, which
  `Queue::tick_with_cost` returns beside the report. A test run without the feature
  fails on `tests/testing_feature.rs`, where it used to pass with the integration suites
  compiled to nothing.
- The specification closes open question 8 by decision 0019: a pull, ack, nack, renew or
  release processed after its lease's `expires_at` but before the lapse succeeds, and
  decision 0019 confirms its five configuration defaults for the MVP.
- `Queue::ack` and `Queue::nack` reset their pocket's consecutive-expiry count, so only
  `max_consecutive_expiries` lapses with no intervening ack, nack, release or revive park
  a pocket; lapses before an ack or a nack no longer count toward it. A renew or pull
  leaves the count, and a repeated ack or nack finds it at zero already. The
  specification says that a pull within a lease extends it on an empty batch.
- BREAKING: `LeaseIds::next` returns `Result<LeaseId, LeaseIdError>`, and a source
  that has no id it has not given before answers `LeaseIdError::Exhausted` on every
  later call. `LeaseIdError` is new, at the crate root beside the other refusal enums,
  with `Exhausted` and `StillActive`, and `PullError` gains `LeaseId`. A pull that
  claims a pocket draws once, before it claims, and refuses an id that is still active
  with `StillActive` rather than draw again, so a refused claim changes nothing; a pull
  within a lease and a pull that finds no pocket never draw. `CountingLeaseIds` issues
  `u64::MAX` once and then answers `Exhausted` instead of wrapping.
- An ack or a nack marks its held record and removes nothing, replacing `Settled` and
  `Deferred`; ack and nack return the lease's new `expires_at`, a repeat of the first
  mark extending the lease and answering the new `expires_at` too, and the other mark is
  refused with the new `LeaseActionError::MarkConflict`, checked after `RecordNotHeld`. The record stays in
  the lease's held set, at the version handed out, until the lease ends, and
  `LeaseView::records` lists each held record as a new `MarkedRecord` with its new
  `Mark`. A release or a lapse reconciles every held record by its mark: an unsettled
  one is queued again at its position, an acked version is consumed, and a nacked one
  becomes a `DeadLetter` only then, decaying `dead_letter_ttl` after the lease's end.
  Every entry one lease end creates is stamped from that end and comes out smallest held
  position first. Decision 0020 records why.
- A supersede never sheds a held version. A publish onto a held key answers
  `Superseded` and waits behind the held version at a fresh arrival position, a still
  higher publish replaces and sheds only that waiting version, and the lease's end
  queues it: at its arrival position behind an acked or nacked version, or at the held
  version's position behind an unsettled one, which is then a superseded record. A key
  acked or nacked under a lease is not pullable again under it.
- A stale publish no longer touches its pocket, so a parked pocket stays parked with its
  count. `PublishError::EqualRank` is a decided refusal: its message says a publish at
  the stored rank is rejected and changes nothing, and no longer calls it a placeholder.
  The specification closes open questions 1 and 9, answers the two the wave's code
  review raised, a supersede shedding a held version and a stale publish reviving a
  parked pocket, and kept six open questions at that point.
- The store seam: `PocketRecords` loses `settle`, `defer` and `free_held` and gains
  `defer_behind_held`, `mark`, `held`, which lists the `MarkedRecord`s, and `end_lease`,
  which applies the six lease-end rows and returns the new `records::EndedVersion`s.
  `RecordStatus::Held` carries the mark, the nack's time and the deferred version's
  arrival position, and `RecordStatus::Deferred` is gone. `check_contract` pins the new
  steps.

### Added

- `docs/specs/pachinko.allium` adds `invariant QueuedHasRecords` on `entity Pocket`
  (`status = queued implies records.count > 0`, raising the specification from `48` to
  `49` invariants, ruled on 2026-11-13) and names it in the `PullWithinLease`
  reachability comment.
- [Decision 0038](docs/decisions/0038-shed-listing-and-new-pocket-first.md) records the
  maintainer's rulings on the root module's two remaining open questions — a read-only
  operator listing of the shed queues (question 2, ruled 2026-11-24) and the opt-in
  `new_pocket_first` deployment switch (question 6, ruled 2026-11-23 and 2026-11-24) —
  with the undecided points still to settle before new tickets land them after the MVP.
- [Decision 0025](docs/decisions/0025-caller-contract.md) gains a dated note (2026-12-29)
  recording the 2026-12-10 ruling that a new lease id's timestamp uses the claim's held
  time `at = max(now, queue.latest)` (the same time as `granted_at`, per decision 0026).
- The queue's workloads as divan benches, W1 publish, W2 supersede, W3 pull 16, ack and
  release, W4 publish with every fifth op a consume step, and W5 pull then lapse on
  tick, each at 10, 1,000 and 100,000 pockets in ops per second, one op a library call;
  `just bench` runs them by hand, never in CI or the gate.
- The invariant walk: a seeded proptest walk over every queue trigger that predicts each
  step's outcome and post-state from the rules, checks all 33 invariants and every
  declared transition after every step, and proves its generator reaches every state
  and outcome; and the scenario catalog in the testing reference, mapping each of the
  95 scenarios to the test that pins it.
- Lease expiry and decay: `Queue::tick` lapses every active lease whose `expires_at`
  has passed, in the time of the leases due rather than active, and reports them in
  `TickReport` with the superseded records and dead letters it decayed. A lapse keeps a
  pocket with records at the front, idles an empty one, and parks one after
  `max_consecutive_expiries` lapses with no ack, nack, release or revive between them,
  until a publish that adds or raises a record revives it.
- The lease actions: `Queue::ack`, `Queue::nack`, `Queue::renew` and `Queue::release`,
  each fenced to the lease it names and refusing, in rule order, with
  `LeaseActionError` (`LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`,
  `MarkConflict`); `PocketFate` for a requeued or idled pocket beside the ended
  `LeaseId` from `release`, and `DeadLetter` for a nacked version kept beside the
  superseded records once its lease ends. An ended lease leaves the registry, and a
  publish revives an idle pocket at the back.
- The library tracer: `Queue` over a record store, a clock and a lease-id source, with
  publish (new pocket, new key, supersede, stale shed), pull (claim the front pocket,
  pull within a lease, no pocket available) and the lease view; the `Clock` and `LeaseIds` effect traits with `FakeClock` and
  `CountingLeaseIds`; the `PocketRecords` store seam with `MemoryRecords`; `Config` with
  the specification's defaults and load checks; one `thiserror` error enum per
  operation; and a `testing` feature with the records contract and the queue snapshot.
- The first behavioural specification, `docs/specs/pachinko.allium`: pockets holding one
  record per key, higher ranks superseding in place, exclusive renewable leases, parking
  after consecutive lease expiries, and decaying superseded records and dead letters.
- Manual divan benchmarks and stable byte fuzzing with a weekly crash-reporting job.
- Workspace mutation testing through `just mutants` and a weekly report workflow.
- An Apache-2.0 library, `libpachinko`, exposing its version.
- A pinned toolchain and tools, the `just initialize` setup, and the read-only
  `just check` gate: linting, tests, coverage, API documentation, dependency checks,
  metrics and a probed effects boundary for the library.
- The handbook, architecture decisions, the pinned Allium checker, and an agent contract with skills and provider bridges.
- GitHub Actions for continuous integration and dependency advisory audits, a shared
  pre-commit hook, and both crates' API reference hosted on GitHub Pages.
- Independent crate releases through cargo-release and a guarded GitHub Release workflow,
  with a semver report for the library. Neither crate is published to crates.io.
- Renovate configuration over the repository's pins, each update held for approval on its dashboard
  except vulnerability fixes, with the pins that stay manual named in the handbook.

### Removed

- The Rust implementation of `libpachinko` (its queue, tests, benches and third-party
  dependencies) was removed for a clean slate before the MVP (decision 0037); the crate
  now holds a stub exposing only `version()`.
- BREAKING: `SettleOutcome` is removed (decision 0025 and `tickets/T51-answers.md`);
  `Queue::ack` and `Queue::nack` return `Result<Timestamp, LeaseActionError>`.
- BREAKING: joining, by decision 0027. `Queue::publisher_joins` and
  `Queue::consumer_joins` are removed with their error enum `JoinError`
  (`PublisherExists`, `ConsumerExists`); `PublisherId` is removed, since no call names a
  publisher; and the refusals of an id that had not joined are removed,
  `PublishError::UnknownPublisher`, `PullError::UnknownConsumer` and
  `LeaseActionError::UnknownConsumer`.
- BREAKING, behind the `testing` feature: `testing::Snapshot` loses its `publishers`
  and `consumers` fields.

## pachinko [Unreleased][pachinko-unreleased]

### Added

- Decision 0039: replaced `bg-validate-agents` with `scripts/check_agents.py`, moved
  agent rules into executable checks (`just public-api` via `scripts/check_public_api.py`
  with its fixture crate, `dependency-policy` via `scripts/check_manifests.py`,
  `check-pins` via `scripts/check_pins.py`, and `pygrep` hooks for `allow` attributes,
  hand-written `Error` impls, and `let`-bound Allium creations), added an asserting doc
  example to `pachinko::run`, annotated every public `Justfile` recipe with `[doc]` and
  `[group]`, and removed `docs/reference/commands.md`, `.github/copilot-instructions.md`,
  and the seven house skills. Removed the handbook pages, crate READMEs and tickets
  README whose content was stale or owned elsewhere, and cut the pages that remain.
- An Apache-2.0 service, `pachinko`, that writes its name and the library version.
- `pachinko serve`: an HTTP/1.1 JSON API over one owner task holding the queue, with
  single-record publish, pull and the lease read, and `GET /healthz`; six flags for the listen address and the specification's five config
  values; the real `SystemClock` and `EpochSerialLeaseIds`; and a clean shutdown on
  SIGTERM or SIGINT (decision 0019).
- The tick lane: a ticker sweeps every `--sweep-ms` (default 1000), on a lane the
  owner polls before its commands, lapsing leases and decaying superseded records and
  dead letters; each sweep that did anything logs one `info` line with its counts.
- The four lease routes, `POST /leases/{lease_id}/ack`, `/nack`, `/renew` and
  `/release`, with the error codes `lease_not_active` (409), `lease_not_yours` (403)
  and `record_not_held` (404), and a 400 `bad_request` for a malformed lease id.
- Batch publish, `POST /records`: one owner command per request answering one outcome
  per row in row order, an equal rank answered for its row alone; and the request-shape limits `--max-batch-rows` (1000), `--max-payload-bytes`
  (1 MiB) and `--max-body-bytes` (16 MiB, replacing axum's 2 MiB default on every route),
  refused as 413 `too_many_rows`, `payload_too_large` and `body_too_large` before any
  row applies, never for want of room.
- Operability for `pachinko serve`: `GET /readyz`, 204 while serving and 503
  `not_ready` while starting or stopping; `--log-level` (default `info`, `RUST_LOG`
  ignored), with the per-request line at `debug`; `--request-timeout-ms` (default
  30000), answering a handler that runs past it 408 `request_timeout`; and
  `--shutdown-grace-ms` (default 5000), after which the service stops waiting for
  open connections and, one more grace period later, aborts those of its own tasks
  still running.
- A closed-loop load generator and lapse probe, `just loadgen`, in the excluded
  `loadgen/` crate with its own lockfile: publish, batch, consume and mix workloads and
  the lapse lag against a running `pachinko serve`, failing closed on any error. It
  runs by hand, never in CI or the gate, and decision 0019 records its figures.
- A digest-pinned container image, `just image`, and a required CI build and run without publication.
- Independent crate releases through cargo-release and a guarded GitHub Release workflow.
  The crate is not published to crates.io.

### Changed

- BREAKING: single publish moved from `PUT /pockets/{pocket_key}/records/{record_key}` to
  `PUT /records/{*name}` (splitting at the last literal `/`, refusing raw `%2F`/`%2f`,
  malformed percent escapes and non-UTF-8 segments, routing `PUT /records/` to 400
  `bad_request` after body checks, and leaving `PUT /records` as 405 Method Not Allowed
  and the old route as 404 Not Found), `POST /records` validates every row's record name
  after `--max-batch-rows` and before base64 decoding (refusing the whole batch with 400
  `bad_request` naming 1-based `row N:` on any invalid name before any row applies),
  `POST /leases/{lease_id}/ack` and `POST /leases/{lease_id}/nack` require `pocket_key`
  beside `consumer_id` and `record_key` (400 `bad_request` when missing; another pocket or
  malformed keys answer 404 `record_not_held` after `lease_not_active` and
  `lease_not_yours`, quoting both keys separately; quoted keys in bad-name, `equal_rank`,
  `record_not_held` and `mark_conflict` messages are quoted whole up to 1,024 UTF-8 bytes
  and cut on a UTF-8 character boundary followed by their byte length when longer),
  `BATCH_ENVELOPE_BYTES` moves from `88`
  to `90` (minimum default `--max-body-bytes` `1,398,194`), `loadgen/` moves to the new
  route and body with per-segment percent-encoding, and wire scenarios `S020`, `S116` and
  `S117` bring the suite to `21` wire scenarios (decision 0030 and
  `tickets/T60-record-names-and-put-route.md`).
- Refusals follow decision 0025 and `tickets/T52-refusals.md` with no wire status, error
  code, JSON shape or route behaviour changes (`crates/pachinko/src/http.rs` and
  `loadgen/` untouched). `crates/pachinko/src/http/leases.rs` and
  `docs/reference/http-api.md` cite `LeaseActionRefusals` as the basis for the queue-side
  refusal order past the transport checks, `crates/pachinko/tests/http.rs` shifts its
  four lease `rule-failure` obligation tags, and new wire scenario `S115` pins 409
  `lease_not_active` for a well-formed lease id never issued across ack, nack, renew and
  release (`19` wire scenarios).
- BREAKING: ack, nack and release wire replies follow decision 0025 and
  `tickets/T51-answers.md`. `POST /leases/{lease_id}/ack` and
  `POST /leases/{lease_id}/nack` answer `200 {"expires_at": <ms>}` for a first mark
  and a repeat alike (`{"outcome": "acked" | "nacked"}` is removed), and
  `POST /leases/{lease_id}/release` answers
  `200 {"pocket": "queued" | "idle", "lease_id": "<uuidv7>"}`, carrying the ended lease's
  id beside the pocket's fate; `loadgen` parses both updated shapes.
- BREAKING: `POST /consumers/{consumer_id}/pull` with `limit` below 1 by a consumer id
  with no active lease claims no pocket and answers 200 `{"outcome": "nothing_claimed"}`
  whether or not a pocket is queued (decision 0025 and
  `tickets/T46-no-claim-without-records.md`). Inside a held lease, it still extends the
  lease and returns an empty batch.
- `pachinko serve` parses the five specification flags (`--lease-ttl-ms`,
  `--max-consecutive-expiries`, `--max-pull-batch`, `--superseded-ttl-ms`,
  `--dead-letter-ttl-ms`) as signed integers through `libpachinko::ConfigBuilder`, so
  well-formed negative values and zero limits exit 1 with
  `pachinko: invalid configuration: the config breaks <bounds>` naming every broken bound
  in declared module order (`ServeError::Config(ConfigError::ConfigRefused(_))`) rather
  than `pachinko: usage:`; malformed inputs and positive overflows past `u64::MAX` or
  `u32::MAX` stay usage errors (`tickets/T47-start-rule-and-config-bounds.md`).
- BREAKING: `lease_id` on HTTP batches and the four lease paths is a 36-character
  hyphenated lower-case RFC 9562 version 7 UUID (`8-4-4-4-12`), replacing the 32-digit
  hex form (decision 0025). Upper case, mixed case, unhyphenated or any other shape
  answers 400 `bad_request`; a well-formed non-v7 UUID passes parsing and answers 409
  `lease_not_active` unconditionally.
- BREAKING: `GET /consumers/{consumer_id}/lease` includes `lease_id` in its JSON body.
- `UuidV7LeaseIds` replaces `EpochSerialLeaseIds`, drawing 64 random bits once at start
  from the operating system's RNG for layout L4 (`r = 64, z = 9`: one zero guard bit,
  64 random bits, 9 zero low bits) and delegating to `libpachinko::lease_ids::next_uuid_v7`;
  the service still refuses to start if the RNG fails. `ServeError::LeaseId` replaces
  `ServeError::LeaseIdsExhausted`, stopping the owner on any `LeaseIdError` while
  leaving that pull unanswered.
- BREAKING: every request body, and each row of a `POST /records` batch, must be a JSON
  object. Within `--max-body-bytes`, any other JSON value, including a positional array
  matching the fields in order, is refused with 400 `bad_request` (on a batch row, naming
  serde's 0-based `records[n]` path) and nothing is applied; a body over
  `--max-body-bytes` is refused with 413 `body_too_large` whatever its shape.
- BREAKING: every JSON request body now refuses any field its route does not read with
  400 `bad_request`, naming the unknown field and, on a batch row, serde's 0-based
  `records[n]` path, and applying nothing. A publish or batch that still sends
  `publisher_id` is therefore refused rather than accepted with the field ignored.
- `SystemClock` anchors `SystemTime::now()` once at startup and adds monotonic
  `Instant::elapsed()`, leaving `Queue::latest` to hold any clock reading behind it and
  removing wall-clock jumps after startup (decision 0026, T55).
- BREAKING: batch publish moved from `POST /publishers/{publisher_id}/publish` to
  `POST /records`. Its body, its reply, its limits and its other refusals are unchanged,
  and an empty `records` is still 400 `bad_request`.
- BREAKING: a publish names no publisher. The body of `PUT /records/{*name}` is
  `{"rank": 1, "payload": "..."}`.
- A consumer id is accepted on first use, by decision 0027.
  `POST /consumers/{consumer_id}/pull` by an id never seen before claims a pocket
  when its `limit` is 1 or more and one is queued.
  `GET /consumers/{consumer_id}/lease` answers 204 for every id that holds no lease,
  where it answered 404 for an id that had not joined. The four lease routes check no
  consumer id: they answer 409 `lease_not_active` and then 403 `lease_not_yours`, as
  they did after the removed check. Two workers that send one consumer id share one
  lease, and nothing detects it.
- The load generator joins nothing, publishes its batches at `POST /records` and sends
  no `publisher_id`.
- Once the lease-id serial is exhausted, the owner stops with `LeaseIdsExhausted` only
  at a pull that needs a new lease id, leaving that pull unanswered; a pull within a
  lease and a pull that finds no pocket are still answered.
  `EpochSerialLeaseIds::exhausted` is removed: an exhausted source answers
  `LeaseIdError::Exhausted` from `next`.
- `just check` runs a twentieth gate, `just test-doc-default`, every doctest with
  default features, and CI's `rust` job runs it too.
- Tickets moved from `tickets/` to `.scratch/tickets/` so every work order lives under
  `.scratch/` (decision 0036, `.scratch/tickets/T87-move-tickets-under-scratch.md`). The
  `shell-fences` hook (`^\.scratch/tickets/.*\.md$`) and `just fix`'s trailing-whitespace
  skip (`^(\.scratch/tickets/.*\.md|quint/mutants/.*\.patch)$`) cover the same files as
  before, leaving the other series under `.scratch/` outside both; `.dockerignore`
  excludes `.scratch/` in place of `tickets/`, and `scripts/quint-exempt-paths.txt` drops
  the dead `tickets/**` entry (covered by `.scratch/**`).
- `just lint` reads untracked files Git does not ignore as well as tracked ones, and
  `just fix` repairs them; the trailing-whitespace fixer leaves the Markdown under
  `tickets/` alone.
- CI runs the load generator's unit tests in a `loadgen` job, one of `check`'s `needs`.
- An ack or a nack over HTTP resets the pocket's count of consecutive lapses that
  `--max-consecutive-expiries` measures.
- An ack or a nack marks its held record (replacing `settled` and `deferred`), sets
  `expires_at` to `at + lease_ttl` (`at` the later of the clock and the queue's latest
  time) and answers 200 `{"expires_at": <ms>}`; a repeat of the first mark sets and
  answers `at + lease_ttl` the same way (so it may answer the same `expires_at` in the
  same millisecond or when the clock sits behind `latest`), and the other mark is
  refused with 409 `mark_conflict`. Each record on the lease read,
  `GET /consumers/{consumer_id}/lease`, carries its `mark`, `unsettled`, `acked` or
  `nacked`, and an acked or nacked record stays there until the lease ends. A nacked
  record becomes a dead letter only when its lease is released or lapses. A publish onto
  a held key answers `superseded` while the version the consumer holds stays held.
- A stale publish leaves a parked pocket parked with its count, and the `equal_rank`
  message no longer calls the refusal a placeholder.
- The README and the handbook's explanation, project and reference pages were rewritten
  from scratch: tables and diagrams first, and prose only where it explains better. The
  README is now for users, and `CONTRIBUTING.md` is new. Four pages were merged into others
  and removed: purpose and scope, layering, quality philosophy and the API reference page.
  The full prior-art survey moved to `.scratch/research/prior-art.md`. The earlier texts
  stay in Git history at commit `73e7e2e`.
- The decision records were rewritten from scratch as short architecture decision records:
  status, context, decision and consequences, with a table or a diagram in place of prose
  where one will do. `scripts/diagrams.py` draws thirteen of the diagrams as SVGs that
  follow the reader's light or dark system theme. Numbers and file names are unchanged and
  14 titles are shorter. The earlier texts stay in Git history at commit `73e7e2e`.

### Removed

- The HTTP/JSON service implementation of `pachinko` (its server, tests, `loadgen/`,
  `fuzz/` and third-party dependencies) was removed for a clean slate before the MVP
  (decision 0037); the crate now holds a stub `run()` and binary that print
  `pachinko <version>` and exit.
- 104 finished or superseded work orders under `.scratch/` (`apalache/`, `python-double/`,
  `quint-model/`, `quint-studio/` and 60 tickets under `.scratch/tickets/`) were removed
  for the clean slate (decision 0037) and stay in Git history at commit `2ea0c5f`; the
  research reports under `.scratch/research/` and the two tickets that still matter
  (`T38`, `T70`) beside `CONVENTIONS.md` and `README.md` stay.
- The bootstrap sections (sections 0 to 10 and 12) of `.scratch/tickets/CONVENTIONS.md`
  were removed for the clean slate (decision 0037), keeping only the live ticket rules in
  sections 11, 13 and 14; the full bootstrap text stays in Git history at commit
  `2ea0c5f`. Section 11's network denial now leaves loopback open on macOS and Linux,
  since tests may use a local port, and section 14 names `claude-opus-5-6`.
- BREAKING: `SettleReply` and the `{"outcome": "acked"}` / `{"outcome": "nacked"}`
  reply fields on ack and nack, replaced by `{"expires_at": <ms>}`.
- BREAKING: the join routes, `POST /publishers/{publisher_id}` and
  `POST /consumers/{consumer_id}`, by decision 0027. Each now answers 404 with no body,
  as any path the router does not know does, and so does the batch route's old path.
- BREAKING: the error codes `publisher_exists` (409), `consumer_exists` (409),
  `unknown_publisher` (404) and `unknown_consumer` (404). Every other code keeps its
  name, its status and its place in the order of checks.

[libpachinko-unreleased]: https://github.com/BiscuitBin/pachinko/commits/main/
[pachinko-unreleased]: https://github.com/BiscuitBin/pachinko/commits/main/
