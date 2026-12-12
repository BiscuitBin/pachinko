---
id: T60
title: "Land slash-delimited record names, InvalidRecordName and PUT /records/{*name} across decision 0030, the specification, Quint model, library, service, double and catalog (T53, ruled)"
status: todo
depends_on: [T48, T52, T53]
parallel_with: []
branch: ticket/t60-record-names-and-put-route
estimated_size: L
---

# T60: Land slash-delimited record names, `InvalidRecordName` and `PUT /records/{*name}` across decision 0030, the specification, Quint model, library, service, double and catalog (T53, ruled)

## Context

`tickets/T53-pockets-as-object-storage.md` researched how Amazon S3, Google Cloud Storage,
MinIO, SeaweedFS and Garage address containers, keys and `/`-delimited folder paths,
recorded the evidence and trade-offs alongside this queue's key behaviour in
`docs/explanation/prior-art.md` ("Evidence for how a pocket is referenced"), and put
options A to D on each confirmed reading to the maintainer at its step 7.

Today `docs/specs/pachinko.allium` types `Pocket.key` and `Record.key` as unbounded
`String` values with no character, segment or length rule. On the wire
(`docs/reference/http-api.md`), single publish uses
`PUT /pockets/{pocket_key}/records/{record_key}`, which requires `%2F` whenever a
folder-style `pocket_key` such as `my-bucket/2026/invoices` contains `/`, rejects an empty
`record_key` at the router with an empty `404 Not Found` while accepting an empty
`pocket_key`, and caps the encoded HTTP/1.1 request target at 65,534 bytes (`414 URI Too
Long`), whereas batch `POST /records`, `crates/libpachinko` and `double/` accept empty
keys, NUL bytes, `/` inside `record_key` and keys past 65,534 bytes.

Nothing in this ticket re-opens a ruling. Where a detail was not fixed by the ruling
below, this ticket puts it to the maintainer at step 2 before locking in the specification
or code, and never guesses.

### The ruling this ticket lands

Ruled by the maintainer on 2026-12-10 in three rounds under
`tickets/T53-pockets-as-object-storage.md` ("The ruling (step 7)"; "(Recommended)" marks
the option suggested in the question dialog):

- **Option C chosen for both Reading 1a and "a pocket key as a folder path"** (Round 1 Q1
  and Q2; confirmed in Round 2 Q1, `"Confirm as written (Recommended)"`):
  1. **Single-publish HTTP route:** single publish becomes `PUT /records/{*name}` (for
     example, `PUT /records/my-bucket/2026/invoices/receipt.pdf`), replacing
     `PUT /pockets/{pocket_key}/records/{record_key}`, with `{*name}` split at its **last
     `/`** into `pocket_key` and `record_key`.
  2. **Key rules in the specification:** a `pocket_key` is one or more non-empty `/`
     segments; a `record_key` is one non-empty segment (so it contains no `/`); the
     decoded full name (`pocket_key + "/" + record_key`) is at most `1,024` UTF-8 bytes;
     NUL (`\0`), CR (`\r`), LF (`\n`), and `.` and `..` segments (any segment equal to
     `"."` or `".."`) are refused, and on `PUT /records/{*name}` an encoded slash (`%2F`
     or `%2f`) in the raw request path is refused; nothing is normalised.
  3. **JSON bodies and replies stay split, and ack and nack gain `pocket_key`:** no JSON
     body or reply gains a `name` field. `POST /records` rows carry `pocket_key` and
     `record_key`. `pull` batch answers and the `lease` view carry the pocket's
     `pocket_key` once and each record's `record_key`. The `ack` / `nack` body, which
     carries `consumer_id` and `record_key` today, gains `pocket_key` (Round 3: `"option
     2, gain pocket_key. Because that's a more guaranteed/safer/more-durable way to
     uniquely reference the thing that is being ack/nack-ed that will be more robust to
     future evolution of the service."`). Round 3 replaces the manager's earlier reading
     of Round 2 Q1's `"ack/nack keep pocket_key and record_key as JSON fields"`, which had
     kept the body at `consumer_id` and `record_key`. What the new field leaves open is
     put to the maintainer at step 2 (open detail 5).
  4. **Flat internal storage and single queue order:** internally `pocket_key` stays one
     flat string in a flat map under one queue and one pocket order.
- **All six bounding rulings stand** (Round 1 Q3,
  `"Keep all six (Recommended), Design: raw-path PUT route"`):
  - One queue per deployment (`"Topics: a deployment is one queue; separate concerns run
    separate deployments"` in `docs/specs/pachinko.allium`).
  - Decision 0023's single queue-wide pocket order (`Pocket.position: Integer when status
    = queued | leased`, landed in `tickets/T49-pocket-position-when-active.md`).
  - Domain vocabulary (`pocket`, `record`, `version`, `rank` in
    `docs/specs/pachinko.allium` and `docs/project/terminology.md`; `"bucket"`, `"object"`
    and `"folder"` are not added as domain terms, and a rank is never called a version).
  - Decision 0025's six named refusals and their relative order; on publish, amended only
    by adding the one new publish refusal below (Round 3's `pocket_key` on `ack` / `nack`
    may amend its lease-action row as step 2 settles, open detail 5).
  - Decision 0027's drop of joining and `POST /records`, amended only by replacing the
    single-publish route `PUT /pockets/{pocket_key}/records/{record_key}` with the
    raw-path route `PUT /records/{*name}`.
  - Exclusions of persistence, authentication and live pocket/record listing
    (`docs/project/purpose-and-scope.md`; `tickets/T39-decide-q2-q6.md` covers shed queues
    only).
- **One new named refusal, `InvalidRecordName`, and decision record `0030`** (Round 2 Q2,
  `"Yes, T60 adds it (Recommended)"`):
  - Name: `InvalidRecordName`.
  - Position in `Publishing`'s refusal guarantee: **between `RankOutOfRange`
    (`tickets/T48-bound-rank-to-signed-64-bit.md`) and `EqualRank`
    (`tickets/T52-refusals.md`)** — so `Publish` checks `RankOutOfRange`, then
    `InvalidRecordName`, then `EqualRank`.
  - Wire mapping: `400 bad_request` on a bad row of `POST /records`, checked across all
    rows before any row applies (while `equal_rank` remains a per-row outcome inside
    `200 {"outcomes": [...]}`), as ruled; `400 bad_request` on `PUT /records/{*name}` is
    this ticket's inference from it, put to the maintainer at step 2 with open detail 3.
  - Decision record: this ticket writes decision record `0030`
    (`docs/decisions/0030-record-names-and-put-route.md`), amending
    `docs/decisions/0025-caller-contract.md` by adding `InvalidRecordName` after `T52` has
    landed the six refusals (and its `ack, nack` row as step 2 settles for `pocket_key`),
    and amending `docs/decisions/0027-no-joining.md`'s single-publish route; it also
    records Round 3's `pocket_key` on the `ack` / `nack` body.
- **Why `depends_on` is `[T48, T52, T53]`:** at T53's step 7 the maintainer answered
  `"T60 now, after T52 (Recommended)"`, `T48` follows from the ruled refusal order because
  `InvalidRecordName` sits directly after `T48`'s `RankOutOfRange` and before `T52`'s
  `EqualRank` in `Publishing`'s refusal guarantee and batch precheck, and `T53` holds the
  2026-12-10 ruling this ticket lands.

### What exists today

Read on `ticket/t53-pockets-as-object-storage` at `504de39` (`origin/quint-spec`
merged in, holding `T37`, `T54` and `T55`), before `T48`, `T50`, `T51` and `T52` have
merged. Step 1 re-reads every file below after `T48` and `T52` (and therefore `T50` and
`T51`) have merged. Since then `T50` has merged into `quint-spec` at `0cfb2db` (#89): the
wire lease id is a 36-character hyphenated lower-case UUIDv7, `GET
/consumers/{consumer_id}/lease` carries `lease_id`, and the specification gains `Lease.id`,
`Queue.last_lease_id` and `@guarantee LeaseIdsNeverReused`.

- **The specification (`docs/specs/pachinko.allium`):**
  - `Vocabulary` (lines 41–102) defines `Pocket` ("named by a pocket key") and `Record`
    ("the one slot a record key has in a pocket") without key syntax or bounds.
  - `entity Pocket` (`key: String`, line 149), `entity Record` (`key: String`, line 202),
    `entity SupersededRecord` (`key: String`, line 255) and `entity DeadLetter` (`key:
    String`, line 269) carry `OnePocketPerKey` and `OneRecordPerKeyPerPocket` (lines
    1158–1168) and no key invariant.
  - Five rules share `when: Publish(pocket_key, record_key, rank, payload)` (lines
    429–550): `PublishIntoNewPocket`, `PublishNewKey`, `Supersede`,
    `DeferBehindHeldVersion` and `DropStalePublish`. Each of the five rules binds
    `let at = max(now, queue.latest)` only where it stamps (`Supersede`,
    `DropStalePublish`), and `surface Timekeeping` (line 1432) states
    `TimeNeverDecreases`: a rejected action does not move `queue.latest`.
  - `surface Publishing` (line 1282) provides `Publish(pocket_key, record_key, rank,
    payload)`. `T52` and `T48` add `@guarantee PublishRefusals` there naming
    `RankOutOfRange`, then `EqualRank`.
  - `surface Consuming` (line 1320) exposes `lease.pocket.key` and `record.key` and, once
    `T52` lands, provides `Ack(party.id, lease_id, record_key)` and `Nack(party.id,
    lease_id, record_key)` under `@guarantee LeaseActionRefusals` (`LeaseNotActive`,
    `LeaseNotYours`, `RecordNotHeld`, `MarkConflict`).
- **The Quint model (`quint/pachinko.qnt`):**
  - `State` maps `pockets: str -> Pocket` (line 106) and `records: (str, str) -> Record`
    (line 107); `guard_PublishIntoNewPocket`, `guard_PublishNewKey`, `guard_Supersede` and
    `guard_DropStalePublish` (lines 274–314) place no constraint on `pocket_key` or
    `record_key`.
  - `module pachinko_walk` (lines 1590–1601) sets `pocketKeys = Set("a", "b", "c")` and
    `recordKeys = Set("k0", "k1", "k2")` (all valid under the new rules), verified under
    `quint/verify.txt` (`pachinko_walk max-steps=5`, `pass-shards=10`). How the model
    represents refusal names is settled by `T52` step 2.
- **The Rust library (`crates/libpachinko/`):**
  - `src/ids.rs` declares `PocketKey(String)` and `RecordKey(String)` via `macro_rules!
    name!` (lines 10–90) with infallible `new(impl Into<String>)` ("The name, from any
    string."), `From<&str>` and `From<String>`.
  - `src/error.rs` declares `PublishError` (currently `EqualRank { key, rank }`, lines
    14–40; `Rank(i64)` makes out-of-range ranks unrepresentable in Rust).
  - `src/queue/types.rs` (`Publication`), `src/queue/publish.rs` (`Queue::publish`),
    `src/queue/pockets.rs` (`BTreeMap<PocketKey, Pocket<R>>`,
    `BTreeSet<(Position, PocketKey)>`) and `src/records/memory.rs`
    (`BTreeMap<RecordKey, Entry>`) store flat string keys with no validation.
  - `src/queue/settle.rs` (`Queue::ack`, `Queue::nack`) checks lease authorisation first
    and then looks up `record_key` in the held set (`RecordNotHeld` -> `MarkConflict`).
- **The HTTP service and workspace callers (`crates/pachinko/`, `loadgen/`):**
  - `crates/pachinko/src/http.rs` registers
    `.route("/pockets/{pocket_key}/records/{record_key}", put(publish))` (line 95) and
    `.route("/records", post(batch::publish_batch))` (line 96). In `matchit` 0.8.4,
    catch-all parameters (`{*name}`) are permitted only at the end of a route and match
    only a non-empty tail; `axum` 0.8.9 percent-decodes `Path` parameters after `matchit`
    matches, so raw `%2F` / `%2f` must be checked on the raw request URI path before
    splitting on `/`. Notice also that `axum` matches the path before dispatching the
    HTTP method, so no route matching a non-empty tail may be added under `/records/...`
    without shadowing valid record names (the exact `/records/`, which `{*name}` cannot
    match, may be routed at step 2).
  - `crates/pachinko/src/http/batch.rs` (`BatchRow`, `batch_rows`, lines 20–82) refuses
    an unknown field on the body or a row while deserializing
    (`#[serde(deny_unknown_fields)]`, `T54`; 400 `bad_request` naming serde's 0-based
    `records[n]`), then validates non-empty `records`, `--max-batch-rows`, base64
    `payload` and `--max-payload-bytes` across all rows (naming 1-based `row N`) before
    sending `Vec<Publication>` to the owner (`src/actor.rs`).
  - `crates/pachinko/src/http/leases.rs` declares `SettleBody { consumer_id, record_key }`
    (`#[serde(deny_unknown_fields)]`, `T54`), the body of `POST /leases/{lease_id}/ack`
    and `/nack`; `docs/reference/http-api.md` (lines 28–29) documents it as
    `{"consumer_id": "c1", "record_key": "k1"}`. `Queue::ack` and `Queue::nack`
    (`crates/libpachinko/src/queue/settle.rs`) and the double's `Queue.ack` and
    `Queue.nack` (`double/pachinko_double/queue.py`, `settle.py`) take the consumer, the
    lease id and the record key, and find the pocket through the lease.
  - `crates/pachinko/src/config.rs` (lines 23–27) sets `BATCH_ENVELOPE_BYTES: usize = 88`
    from `{"records":[{"pocket_key":"","record_key":"","rank":-9223372036854775808,"payload":""}]}`,
    mirrored in `docs/reference/configuration.md` (lines 28–33). With non-empty keys (at
    least 1 byte each, `"a"` and `"k"`) and the longest rank literal
    (`-9223372036854775808`), the shortest valid 1-row batch envelope around a maximum
    payload is 90 bytes (`1,398,194` bytes with default `--max-payload-bytes`).
  - Callers and examples still using `/pockets/.../records/...`:
    `crates/pachinko/src/http.rs` (lines 95, 357, 477, 700),
    `crates/pachinko/src/serve.rs` (line 437), `crates/pachinko/tests/binary.rs` (line
    213), `crates/pachinko/tests/batch_publish.rs` (lines 100, 340),
    `crates/pachinko/tests/http.rs` (lines 92, 344, 766), `loadgen/src/client.rs` (lines
    22, 125, 292), `README.md` (line 123), `docs/how-to/test-and-debug.md` (line 88),
    `docs/reference/http-api.md` (line 24) and `CHANGELOG.md` (line 241, under
    `## pachinko [Unreleased]` at line 193).
- **The Python double (`double/`):**
  - `double/pachinko_double/model.py` (`Pocket.key: str`, `Record.pocket: str`,
    `Record.key: str`) and `queue.py` (`dict[str, Pocket]`,
    `dict[tuple[str, str], Record]`) store flat strings.
  - `double/pachinko_double/publish.py`, `refusals.py` and `exceptions.py` raise
    `EqualRankRefused` on an equal rank today (`refusals.py`, S017); `T48` adds
    `RankOutOfRange` and `T52` lands the named refusals. None has a record-name check yet.
- **Scenario S020 and the catalog (`docs/reference/testing.md`):**
  - A literal scan across `crates/libpachinko/tests`, `crates/pachinko/tests` and
    `double/tests` at `504de39` found that **S020**
    (`payload_bytes_and_keys_round_trip_unchanged`) is the only existing test with literal
    keys that violate the new rules: `crates/libpachinko/tests/queue/publish.rs` (line
    286) and `double/tests/test_publish.py` (line 217) embed `\0` (NUL) in `record_key`,
    and `crates/pachinko/tests/http.rs` (line 232) puts `/` in `record_key`
    (`"key with spaces/and slashes é"`) and percent-encodes `/` as `%2F` in `pocket_key`.

### Open details to put to the maintainer at step 2

Before editing `docs/specs/pachinko.allium` or any code, step 1 trials the Allium 3.6.1
and Quint forms and step 2 puts any open choice below (alongside any conflict uncovered in
`T48` or `T52`'s merged text) to the maintainer:

1. **Allium 3.6.1 representation of the key rules:** Allium 3 has no built-in UTF-8 byte
   length or `/` segment-splitting operator on `String`. Step 1 tests candidate forms
   through `just check-specs`, `just analyse-specs` and `just plan-spec pachinko`: for
   example a black-box predicate such as `valid_record_name(pocket_key, record_key)`
   (`allium-skill-reference/allium/language-reference.md`, "Black box functions") in
   `requires` guards on the five `Publish` rules, with an invariant on the entities,
   alongside `@guarantee PublishRefusals`. Per the `spec-change` skill, the rule is stated
   as guards and outcomes. If every trialled guard form fails `just check-specs`, step 2
   presents the checker output and stops rather than falling back to prose; otherwise step
   2 presents the verified excerpt and any `rule-failure` obligation-ID shift.
2. **`libpachinko` key types and `ack` / `nack` refusal precedence:** the 1,024-byte cap
   is over the combined name `pocket_key + "/" + record_key`, so `PocketKey` and
   `RecordKey` cannot enforce the cap independently, and on `ack` / `nack` an invalid
   `record_key` must still reach `LeaseNotActive` -> `LeaseNotYours` -> `RecordNotHeld`
   under decision 0025's `LeaseActionRefusals` order. Step 2 confirms whether
   `PocketKey::new` and `RecordKey::new` remain infallible `String` wrappers (with a
   validation helper and `Queue::publish` returning `Err(PublishError::InvalidRecordName
   { ... })`, plus what fields `InvalidRecordName` carries in Rust and in `double/` under
   `T51`/`T52`'s refusal-argument rule), or whether a validated `RecordName` / fallible
   constructor is also exported.
3. **Wire check order on `PUT /records/{*name}` and `POST /records`, `PUT /records/`, and
   `BATCH_ENVELOPE_BYTES`:**
   - On `PUT /records/{*name}`, reading `BoundedJson<PublishBody>` before validating the
     raw URI path checks `--max-body-bytes` (`413`) and `RankOutOfRange` (`400`) before
     raw-path `%2F` / malformed percent escapes / UTF-8 / `InvalidRecordName` (`400`),
     matching `RankOutOfRange` -> `InvalidRecordName`, and settle whether a malformed
     percent escape such as `%`, `%2` or `%zz` / `%GG` (which `percent-encoding`'s decoder
     keeps as literal bytes today) is refused with `400 bad_request` via strict
     two-hex-digit per-segment decoding (so `k%GG` never aliases `k%25GG`) or kept as
     literal characters of the name. The handler takes the name from the raw URI and no
     bare `Path` extractor (or wraps it in `Result` as `publish` does today), so a capture
     that fails Axum's UTF-8 decoding cannot refuse before the body checks step 2 puts
     first; a wire test sends an oversized body to `PUT /records/a/%FF`. `PUT /records`
     (no trailing slash) hits `POST /records` and answers `405 Method Not Allowed`;
     `PUT /records/` (empty catch-all tail) answers `matchit`'s empty `404 Not Found`
     unless routed explicitly to `400 bad_request`.
   - Confirm that a key whose decoded text contains `%2F` (sent literally in a
     `POST /records` row as `"x%2Fy"`, or percent-encoded once on `PUT` as `x%252Fy`) is a
     valid key.
   - On `POST /records`, confirm the exact row-check order in `docs/reference/http-api.md`
     between `--max-body-bytes`, JSON deserialization (including `T54`'s unknown-field
     refusal, naming serde's 0-based `records[n]` path) and non-empty `records`,
     `--max-batch-rows`, `RankOutOfRange`, `InvalidRecordName` (a route check naming the
     1-based offending `row N`, like base64 and payload size), base64 `payload` and
     `--max-payload-bytes`, all checked across every row before any row reaches the owner.
   - Confirm updating `BATCH_ENVELOPE_BYTES` from `88` to `90` in
     `crates/pachinko/src/config.rs` and `docs/reference/configuration.md` so the floor
     reflects the shortest valid non-empty keys (`"a"` and `"k"`) with the longest rank
     literal.
4. **Quint model scope for `InvalidRecordName`:** confirm against `T52` and `T48`'s merged
   `quint/pachinko.qnt` whether `pachinko_walk` keeps valid keys only, or adds a
   multi-segment valid pocket key and/or one invalid key domain value with a property and
   mutant (measured first so `quint/verify.txt`'s `max-steps=5` budget is preserved).
5. **`pocket_key` on `ack` / `nack` (Round 3).** The ruling adds the field; step 2 settles
   the rest, each with the recommendation step 1's evidence supports:
   - Whether `pocket_key` is required on both bodies, or optional, and what a missing one
     answers and where (one candidate: `400 bad_request` from deserialization, as a
     missing `record_key` answers today).
   - What a `pocket_key` other than the lease's pocket answers, and where that sits in
     `LeaseActionRefusals` (`LeaseNotActive` -> `LeaseNotYours` -> `RecordNotHeld` ->
     `MarkConflict`): an existing refusal such as `RecordNotHeld` (no named record is held
     under the lease) or a new named refusal with its own place in the order, which would
     amend decision 0025 a second time. Input from `T50` (merged at `0cfb2db`): under
     `@guarantee LeaseIdsNeverReused` a lease id names at most one lease, and so at most
     one pocket, and the lease read now returns `lease_id` beside `pocket_key`; once the
     id resolves to an active lease, a `pocket_key` other than that lease's pocket can
     only be a caller error.
   - Whether the specification's `Ack` and `Nack` triggers, `Consuming`'s `provides`, the
     Quint model, `Queue::ack` / `Queue::nack` and the double take `pocket_key`, or the
     service checks it against the lease on the wire alone.
   - Whether the key rules apply to `pocket_key` on `ack` / `nack` (refusing a malformed
     one before the lease checks would change the order decision 0025 fixes), or a
     malformed `pocket_key` is simply one no lease holds.

### The other tickets

- **T48** (`tickets/T48-bound-rank-to-signed-64-bit.md`) lands the signed 64-bit rank
  bound and `RankOutOfRange`, which precedes `InvalidRecordName`. Must be merged first.
- **T50, T51 and T52** (`tickets/T50-lease-id.md`, `tickets/T51-answers.md`,
  `tickets/T52-refusals.md`) land decision 0025's lease ids, action answers and the six
  named refusals (`@guarantee PublishRefusals` and `@guarantee LeaseActionRefusals`). Must
  be merged first. `T50` is `done` and merged at `0cfb2db` (#89); `T51` and `T52` are not
  merged. Step 1 reads `T51` and `T52`'s hand-backs for what a refusal carries in
  the module and in `double/`, and how `quint/pachinko.qnt` carries refusal names.
- **T54** (`tickets/T54-reject-unknown-fields.md`, `done`, merged before `T60`) refuses an
  unknown field on every JSON request body (`#[serde(deny_unknown_fields)]` on
  `PublishBody`, `PullBody`, `BatchBody`, `BatchRow`, `SettleBody` and `LeaseBody`) with
  400 `bad_request`, naming a row's field by serde's 0-based `records[n]` path. `T60`
  keeps that attribute on the body of `PUT /records/{*name}`, and places
  `InvalidRecordName` in `docs/reference/http-api.md`'s batch check table after the
  deserialization row, naming the 1-based `row N` as the route's other row checks do.
- **T55** (`tickets/T55-land-clock-model.md`, `done`, merged before `T60`) landed decision
  0026's clock model: `Queue::publish` reads the clock only inside the stamp that
  `Supersede` and `DropStalePublish` call, and a refused publish leaves `queue.latest`
  alone (`TimeNeverDecreases`; S098, S099). `InvalidRecordName` is checked before
  `self.pockets.publish(...)` in `crates/libpachinko` and before the five `Publish` rules
  in `double/`, so an invalid name reads no clock and moves no `latest` in either; a test
  in the pattern of S098, plus a read count, pins it (step 5).
- **T39** (`tickets/T39-decide-q2-q6.md`, `deferred`) lists `SupersededRecord` and
  `DeadLetter` entries read-only; both entities keep `pocket` and `key` strings.

### Risks (`CONVENTIONS.md` §13)

- **The specification moves first** (`AGENTS.md`, invariant 1). Decision `0030` and
  `docs/specs/pachinko.allium` pass `just check-docs`, `just check-specs` and
  `just analyse-specs` before code edits.
- **Percent-decoding before splitting on `/` corrupts the boundary.** `axum`'s `Path`
  extractor decodes `%2F` and `%2f` into `/` before the handler sees the string, which
  would turn `PUT /records/a/x%2Fy` into pocket `"a/x"` and record `"y"` instead of
  refusing `%2F`. The handler must inspect the raw request URI path (`OriginalUri` or
  `Request::uri`) before percent-decoding each `/`-separated segment.
- **Path shadowing under `/records`.** `axum` selects a route by path before matching the
  HTTP method. Registering any route that matches a non-empty tail under `/records/` (for
  example `/records/search`) would shadow a valid record name on `PUT /records/{*name}`.
  `/records` (collection `POST`), `/records/{*name}` (item `PUT`) and, only if step 2
  rules `400` for `PUT /records/`, an explicit `/records/` route can coexist (`matchit`
  0.8.4 routes `/bar`, `/bar/` and `/bar/{*catchall}` together). Nothing else with a
  non-empty tail may sit under `/records/`.
- **Client or proxy dot-segment collapsing.** HTTP clients and proxies may collapse `/./`
  or `/../` in a URI before sending it; library, double, `POST /records` and raw-URI
  wire tests (over `TcpStream` in `crates/pachinko/tests/http.rs`) must exercise `.` and
  `..` segments directly so HTTP client normalisation does not mask a broken server check.
- **Refusal order and batch atomicity.** A publish that is both out-of-range in `rank` and
  invalid in record name must fail with `RankOutOfRange` (not `InvalidRecordName`), and a
  publish that is both invalid in record name and at the stored rank of an existing record
  (impossible for a stored valid record, or tested via invalid state guard) or in a batch
  with an `equal_rank` row must fail with `InvalidRecordName` across the whole batch
  before any earlier valid row applies.
- **Quint verification budget.** `quint/verify.txt` is never weakened; any new domain
  element or property in `quint/pachinko.qnt` is timed before relying on it.
- **Coverage and `lychee` over `tickets/`.** Every new validation branch in
  `crates/libpachinko` and `crates/pachinko` has unit and wire tests keeping line coverage
  >= 90%, and ticket prose writes every path and URL as a code span.

## Goal

Decision record `0030` records T53's 2026-12-10 ruling and amends decisions `0025` and
`0027`. `docs/specs/pachinko.allium` states the record-name rules (`pocket_key` one or
more non-empty `/` segments, `record_key` one non-empty segment, `pocket_key + "/" +
record_key` at most 1,024 UTF-8 bytes, NUL, CR, LF and `.` or `..` segments refused,
nothing normalised) and places `InvalidRecordName` between `RankOutOfRange` and
`EqualRank` in `Publishing`'s refusal guarantee; `Consuming`'s four lease refusals keep
their order, and its `Ack` and `Nack` carry `pocket_key` only if step 2 rules the check
below the wire. `quint/pachinko.qnt`, `crates/libpachinko`, `crates/pachinko`, `loadgen/`,
`double/` and the handbook/catalog match: single publish is `PUT /records/{*name}` split
at the last literal `/` with `%2F`/`%2f` refused, no JSON body or reply gains a `name`
field, the `ack` / `nack` body gains `pocket_key` beside `consumer_id` and `record_key`
(answering as step 2 settles when it is missing or names another pocket), `POST /records` refuses
the whole batch with `400 bad_request` on any `InvalidRecordName` row before any row
applies, internal storage keeps flat `pocket_key` strings in one queue and one pocket
order, S020 round-trips valid multi-segment Unicode keys and all 256 payload bytes, and
new catalog scenarios pin `InvalidRecordName` and its precedence across every layer.

## Non-goals

- No topics, no namespace above the pocket, no prefix-scoped or folder-named `Pull`, and
  no second pocket order (`docs/decisions/0023-pocket-order.md` stands).
- No pocket or record `GET` / `DELETE` / listing route, no authentication, and no pocket
  eviction (`docs/project/purpose-and-scope.md` stands).
- No key normalisation (no case folding, Unicode normalisation, trimming, `\`-to-`/`
  rewriting or dot-segment resolution).
- No change to JSON field names on `POST /records`, `POST /consumers/{consumer_id}/pull`
  or `GET /consumers/{consumer_id}/lease`, and none on `POST /leases/{lease_id}/ack` and
  `/nack` beyond adding `pocket_key`; `/renew` and `/release` name no record and are
  unchanged.
- No reordering of `Consuming`'s four lease refusals (`LeaseNotActive`, `LeaseNotYours`,
  `RecordNotHeld`, `MarkConflict`); a refusal for a `pocket_key` other than the lease's
  pocket is only what step 2 settles.
- No hierarchical directory tree in `crates/libpachinko`, `double/` or
  `quint/pachinko.qnt`.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/decisions/0030-record-names-and-put-route.md` | new | Decision 0030 recording T53's 2026-12-10 ruling, amending decisions 0025 and 0027 |
| `docs/decisions/0025-caller-contract.md` | shared, own lines | Dated amendment pointer adding `InvalidRecordName` between `RankOutOfRange` and `EqualRank`, and amending the `ack, nack` row for `pocket_key` as step 2 settles |
| `docs/decisions/0027-no-joining.md` | shared, own lines | Dated amendment pointer replacing `PUT /pockets/{pocket_key}/records/{record_key}` with `PUT /records/{*name}` |
| `docs/decisions/README.md`, `docs/manifest.yml`, `docs/README.md` | shared, own lines | Register decision 0030 (`docs/README.md` only if decision records are listed directly there) |
| `docs/specs/pachinko.allium` | shared, own lines | Key rules in Vocabulary, entities/invariants and `Publish` rules; `InvalidRecordName` between `RankOutOfRange` and `EqualRank` in `Publishing`'s refusal guarantee; `pocket_key` on `Ack` / `Nack` and their rules if step 2 so rules |
| `docs/project/terminology.md` | shared, own lines, conditional | Only if `docs/specs/pachinko.allium`'s Vocabulary adds or revises a domain term row (no `"bucket"`, `"object"` or `"folder"` domain terms) |
| `quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/verify.txt`, `docs/decisions/0022-quint-model-of-the-queue.md`, `quint/traces/*`, `scripts/quint-traces.py`, `crates/libpachinko/tests/queue/walk/replay.rs`, `crates/libpachinko/tests/queue/walk/model/trace.rs`, `double/tests/test_replay.py` | shared, own lines, conditional on what `T52` and `T48` merged and step 2 settles, and each path only where the landing tree holds it | Align `Publish` guards, refusal representation, mutants and any landed trace fixtures/replays with `InvalidRecordName` and the key rules |
| `crates/libpachinko/src/ids.rs`, `src/error.rs`, `src/lib.rs`, `src/queue/publish.rs`, `src/queue/types.rs` | shared, own lines | Record-name validation rules, updated `PocketKey` / `RecordKey` docs (and any helper settled at step 2), `PublishError::InvalidRecordName`, and check in `Queue::publish` before `EqualRank` and before reading/advancing the clock |
| `crates/pachinko/src/http/leases.rs`, `loadgen/src/client.rs` (ack request) | shared, own lines | `SettleBody` gains `pocket_key` (Round 3), checked against the lease as step 2 settles |
| `crates/libpachinko/src/queue/settle.rs`, `double/pachinko_double/queue.py`, `settle.py` | shared, own lines, conditional on step 2 | `Queue::ack` / `Queue::nack` and the double's `ack` / `nack` take `pocket_key` only if step 2 rules the check below the wire |
| `crates/libpachinko/tests/queue/publish.rs`, `settle.rs`, `lease.rs`, `expiry.rs`, `invariants.rs`, `walk.rs`, `walk/model.rs` | shared, own lines | Revise S020 to valid multi-segment Unicode keys; add `InvalidRecordName` and precedence tests; update any moved `rule-failure` obligation tags and walk labels if needed |
| `crates/libpachinko/README.md`, `docs/reference/api.md`, `docs/explanation/architecture.md` | shared, own lines | Document `PublishError::InvalidRecordName` and key rules (`architecture.md` only if step 2 adds a crate-root value or helper) |
| `crates/pachinko/src/http.rs`, `src/http/batch.rs`, `src/actor.rs`, `src/config.rs`, `src/serve.rs` | shared, own lines | `PUT /records/{*name}` raw-path `%2F`/`%2f` check, per-segment percent-decoding to UTF-8 (strict or not as step 2 settles) and last-`/` split; `InvalidRecordName` -> `400 bad_request` on single `PUT` and whole-batch precheck on `POST /records`; `BATCH_ENVELOPE_BYTES` as step 2 settles; `serve.rs` test request path |
| `crates/pachinko/tests/http.rs`, `tests/batch_publish.rs`, `tests/binary.rs` | shared, own lines | Move all single-publish calls to `PUT /records/{*name}`; revise S020 `round_trip`; raw `TcpStream` and client tests for `%2F`/`%2f`, `.`/`..`, NUL/CR/LF, empty segments, single-segment `PUT /records/receipt.pdf`, `PUT /records`, `PUT /records/`, 1,024/1,025-byte boundary, `RankOutOfRange` -> `InvalidRecordName` -> `EqualRank`, whole-batch rollback on `POST /records`, and invalid `record_key` on `ack`/`nack` |
| `loadgen/src/client.rs` | shared, own lines | Update single-publish request builder and comments from `/pockets/{pocket_key}/records/{record_key}` to `/records/{pocket_key}/{record_key}` |
| `double/pachinko_double/refusals.py`, `exceptions.py`, `publish.py`, `model.py`, `invariants.py` | shared, own lines | `InvalidRecordName` refusal class and export; record-name check after `RankOutOfRange` and before `Publish` rule dispatch / `EqualRank` with unchanged state and clock |
| `double/tests/test_publish.py`, `test_ack_nack.py`, `test_interface.py`, `test_coverage.py`, `double/README.md`, `double/SPEC-NOTES.md` | shared, own lines | Revise S020; add `InvalidRecordName` and precedence tests; update exported exception assertions, `SCENARIO_COUNT`, `double/README.md` and `double/SPEC-NOTES.md` |
| `docs/reference/http-api.md`, `docs/reference/configuration.md`, `docs/reference/testing.md`, `docs/how-to/test-and-debug.md`, `docs/explanation/prior-art.md`, `README.md`, `CHANGELOG.md` | shared, own lines | Update route table, key rules, batch precheck table, `BATCH_ENVELOPE_BYTES` prose as step 2 settles, curl walkthroughs, S020 and new scenario rows, dated pointer in `prior-art.md`, and `Unreleased` changelog entries |
| `tickets/README.md` | shared, own lines | T60's Status cell |
| `tickets/T60-record-names-and-put-route.md` | ticket | `status:` and hand-back notes |

## Steps

**A delta from `CONVENTIONS.md` §14, for every adversarial review below.**
Run §14's Codex command (`-m gpt-6.2-sol`) at high reasoning effort, by the maintainer's
instruction, unless the maintainer names another model on the day.

0. **Worktree and baseline.** Create `ticket/t60-record-names-and-put-route` and its
   worktree from `main` (or the confirmed integration base if `T48`, `T52` and `T53`
   merged onto another base; **stop and ask** if the base does not hold `T48`, `T52` and
   `T53`, whose merge brings `T54` and `T55` with it at `504de39`) after `T48`, `T52` and
   `T53` have merged (`CONVENTIONS.md` §11). Run `just initialize` (network, authorised by
   this step). Run `just check` on the untouched worktree before any edit and quote its
   last line as the baseline.
1. **Re-read the merged state and trial the specification form (`plan-change` skill).**
   Read `docs/decisions/0025-caller-contract.md`, `docs/decisions/0027-no-joining.md`, and
   what `T48`, `T50`, `T51` and `T52` merged (including `T51` and `T52`'s hand-back
   answers on what arguments a refusal carries and how `quint/pachinko.qnt` represents
   refusal names, plus `T54`'s and `T55`'s merged text, both merged into `T53`'s branch at
   `504de39`, so on any base that holds `T53`). Run `just plan-spec pachinko`
   and save the "before" obligation list. Trial the candidate Allium 3.6.1 representation
   of the record-name rules in `docs/specs/pachinko.allium` through `just check-specs`,
   `just analyse-specs` and `just plan-spec pachinko`, restoring the file with
   `git restore docs/specs/pachinko.allium` afterwards, and note every obligation ID added
   or shifted. Inspect `quint/pachinko.qnt` and `quint/mutants/` to determine what
   `InvalidRecordName` touches under `T52`'s merged refusal representation.
2. **Authorisation required: settle open details before editing.** Present the maintainer
   with the step 1 evidence and ask the open points listed under "Open details to put to
   the maintainer at step 2" (only those not already settled by `T48` / `T52`'s merged
   text): (a) the verified Allium 3.6.1 form for the key rules; (b) `libpachinko`'s
   `PocketKey` / `RecordKey` constructor boundary and `InvalidRecordName`'s carried fields
   in Rust and `double/`, preserving `LeaseNotActive` -> `LeaseNotYours` ->
   `RecordNotHeld` on `ack` / `nack`; (c) exact check ordering on `PUT /records/{*name}`
   and `POST /records`, malformed percent escapes (`%zz` / `%GG`), decoded literal
   `"%2F"` keys, `PUT /records/` (`404` vs `400`), and `BATCH_ENVELOPE_BYTES` (`88` ->
   `90`); (d) Quint domain/property scope for `InvalidRecordName`; and (e) `pocket_key` on
   `ack` / `nack` (open detail 5).

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T60-1, before the stop:
   verify every statement in the step 2 brief against the merged tree and confirm nothing
   asks to reopen a point T53's 2026-12-10 ruling already fixed. Then stop until the
   maintainer answers, and quote the answers in the hand-back, dated.
3. **Decision record `0030` (`review-docs` skill).** Write
   `docs/decisions/0030-record-names-and-put-route.md` recording the 2026-12-10 ruling and
   step 2's answers, add dated amendment notes to
   `docs/decisions/0025-caller-contract.md` and `docs/decisions/0027-no-joining.md`, and
   register `0030` in `docs/decisions/README.md` and `docs/manifest.yml` (and
   `docs/README.md` if needed). Run `just check-docs`.
4. **The specification and the Quint model (`spec-change` skill).** Apply the confirmed
   record-name rules and `InvalidRecordName` (between `RankOutOfRange` and `EqualRank` in
   `Publishing`'s refusal guarantee, keeping the order of `Consuming`'s four lease
   refusals, and `pocket_key` on `Ack` / `Nack` only if step 2 ruled the check below the
   wire) to
   `docs/specs/pachinko.allium` (and `docs/project/terminology.md` only if a Vocabulary
   term row changed). Run `just check-specs`, `just analyse-specs` and
   `just plan-spec pachinko`, recording the "after" obligation mapping. In the same
   change, update `quint/pachinko.qnt` (and any affected `quint/mutants/*.patch`, trace
   fixtures and replays) per step 2's answer, timing any new property before relying on it
   and stopping if `quint/verify.txt`'s bound or CI budget is threatened. Run
   `just check-quint` and `just verify-quint`.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T60-2: over decision `0030`,
   the specification diff and the Quint diff.
5. **Obligation tags and red-first tests.** Update any shifted `rule-failure` obligation
   tags in `crates/` in one pass. Revise S020 across
   `crates/libpachinko/tests/queue/publish.rs`, `crates/pachinko/tests/http.rs` and
   `double/tests/test_publish.py` to round-trip valid multi-segment Unicode/space
   `pocket_key` values (such as `"my-bucket/2026/ünïcode 😀"`), single-segment
   Unicode/space `record_key` values, and all 256 payload bytes without normalisation.
   Write failing tests across the library, the double and HTTP (`TcpStream` raw requests
   for `%2F`, `%2f`, `/./` and `/../` so no HTTP client normalises them first) covering:
   - valid single-segment and multi-segment `pocket_key` + single-segment `record_key` on
     `PUT /records/{*name}` (with per-segment percent-encoding for spaces, `#`, `?`, `%25`
     and UTF-8, and literal `/` separators) and `POST /records`, including exact 1,024
     UTF-8 bytes in `pocket_key + "/" + record_key`, `.hidden` / `receipt.v1.pdf` names
     that are not `.` or `..` segments, and a key whose decoded text contains `%2F` (sent
     literally as `"x%2Fy"` on `POST /records` and as `PUT /records/a/x%252Fy` on `PUT`,
     pinning step 2's answer on both routes);
   - `InvalidRecordName` and raw-URI refusals: empty `pocket_key` or `record_key`,
     single-segment `PUT /records/receipt.pdf` (no `/`), leading `/`, trailing `/`,
     doubled `//` empty segments, `/` inside `record_key` on `POST /records` and
     library/double `publish`, `%2F` and `%2f` anywhere in `{*name}` on `PUT`, `.` and
     `..` segments in either key, NUL (`\0`), CR (`\r`), LF (`\n`), 1,025 UTF-8 bytes,
     and a malformed percent escape (`%`, `%2`, `%GG`) and a percent-decoded segment that
     is not UTF-8 (`%FF`) on `PUT` answering `400 bad_request` with `k%GG` never stored as
     `k%25GG` (as step 2 settles), plus an oversized body sent to `PUT /records/a/%FF`
     answering `413 body_too_large`;
   - route edge cases: old `PUT /pockets/a/records/k` answering `404 Not Found`,
     `PUT /records` answering `405 Method Not Allowed`, and `PUT /records/` answering as
     settled at step 2;
   - refusal precedence and state/clock preservation: `RankOutOfRange` beating
     `InvalidRecordName` when both fail, `InvalidRecordName` beating `EqualRank` and
     leaving state and `queue.latest` untouched (`Snapshot.latest` in both
     implementations, as S098 checks for an equal rank) and no clock read: in Rust a
     test-local `Clock` in `crates/libpachinko/tests/queue/publish.rs` that counts its
     reads (in the pattern of `SteppingClock` at
     `crates/libpachinko/tests/queue/decay.rs:171`), in `double/` `clock.reads`, as its
     S098 compares; `POST /records` rejecting the whole batch with `400 bad_request`
     naming the 1-based row when row 2 has an invalid name after a valid row 1 (with row 1
     not applied); and `ack` / `nack` with an invalid `record_key` (and a `pocket_key`
     that passes the checks step 2 settled) still answering `LeaseNotActive` (`409`),
     `LeaseNotYours` (`403`) and `RecordNotHeld` (`404`) in that order;
   - `pocket_key` on `ack` / `nack` (Round 3): the lease's own `pocket_key` acks and nacks
     as today, and a missing `pocket_key`, one naming another pocket and a malformed one
     answer as step 2 settled, on the wire and, if step 2 so rules, in the library and the
     double.
6. **Library, service, `loadgen` and double implementation (`rust-change` skill).**
   Implement the record-name validator and `PublishError::InvalidRecordName` in
   `crates/libpachinko`; switch `crates/pachinko` to `PUT /records/{*name}` with raw-URI
   `%2F`/`%2f` rejection, strict per-segment percent-decoding (every `%` followed by two
   hex digits, as step 2 settles) to UTF-8 and last-`/` splitting, wire the batch precheck
   in `crates/pachinko/src/http/batch.rs`, add `pocket_key` to `SettleBody` in
   `crates/pachinko/src/http/leases.rs` (and below the wire as step 2 settled), update `config.rs`'s `BATCH_ENVELOPE_BYTES`
   only as step 2 settled, update `serve.rs`, existing HTTP/batch/binary tests and
   `loadgen/src/client.rs`; implement and export `InvalidRecordName` in `double/`. Run
   `just fmt-check`, `just clippy`, `just test`, `just test-loadgen`, `just coverage`,
   `just doc`, `just effects` and `just python-double`.
7. **Handbook, notes and changelog (`review-docs` skill).** Update
   `docs/reference/http-api.md`, `docs/reference/configuration.md`,
   `docs/reference/testing.md` (S020 and new scenario rows, updating `SCENARIO_COUNT` in
   `double/tests/test_coverage.py`), `docs/reference/api.md`,
   `docs/how-to/test-and-debug.md`, `docs/explanation/prior-art.md` (dated pointer to
   decision `0030`), `crates/libpachinko/README.md`, `README.md`, `double/README.md`,
   `double/SPEC-NOTES.md` and `CHANGELOG.md` (rewrite the `## pachinko [Unreleased]` entry
   at line 241 to name `PUT /records/{*name}`, and add a BREAKING entry for the move). Run
   `just check-docs` and `just python-double`.
8. **Close (`project-check` skill).** Run `git fetch origin` (network, authorised by this
   step) and merge or rebase onto the remote-tracking base branch step 0 settled
   (`CONVENTIONS.md` §11). Re-check `quint/pachinko.qnt` and any newly merged tickets
   (`T46`, `T47`), set `status: done` here and in `tickets/README.md`, and write the
   hand-back notes.

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T60-3: the whole diff, both
   lenses (`review-change` questions included). Can `%2F` or `%2f` on `PUT /records/{*name}`
   smuggle a `/` into `record_key`? Can an HTTP client's dot-segment collapsing hide a
   missing `.` / `..` check? Does a batch with an invalid row 2 apply row 1? Does an
   out-of-range rank with an invalid name report `InvalidRecordName` instead of
   `RankOutOfRange`? Does `ack` or `nack` with an invalid `record_key` fail with `400`
   instead of `LeaseNotActive` / `LeaseNotYours` / `RecordNotHeld`? Can an `ack` or `nack`
   naming another pocket's `pocket_key` mark a record under this lease? Does any live code,
   test or handbook page still call `/pockets/{pocket_key}/records/{record_key}` as
   current? Then rerun and requote Verification at the commit after the review's fixes,
   `just check` included (`CONVENTIONS.md` §11: a §14 fix round makes an earlier quote
   stale).

   **Authorisation required:** pushing the branch and opening the pull request are each
   asked for separately.

## Acceptance criteria

- Step 2's answers from the maintainer are quoted and dated in the hand-back before any
  specification or code commit chose among open details.
- `docs/decisions/0030-record-names-and-put-route.md` is registered in
  `docs/decisions/README.md` and `docs/manifest.yml`, and decisions `0025` and `0027`
  carry dated amendment notes.
- `docs/specs/pachinko.allium` states the record-name rules and places `InvalidRecordName`
  between `RankOutOfRange` and `EqualRank` in `Publishing`'s refusal guarantee, keeps the
  order of `Consuming`'s four lease refusals, and carries `pocket_key` on `Ack` / `Nack`
  only if step 2 ruled the check below the wire; `just check-specs` and
  `just analyse-specs` pass.
- `quint/pachinko.qnt` and `quint/mutants/` match the updated specification per step 2,
  and `just check-quint` and `just verify-quint` pass without lowering `quint/verify.txt`.
- `crates/libpachinko` and `double/` enforce the record-name rules on `Publish` with
  `InvalidRecordName` (after `RankOutOfRange` and before `EqualRank`, with state and clock
  unchanged on refusal), keep flat `pocket_key` maps under one queue and one pocket order,
  and keep `ack` / `nack` checking `LeaseNotActive` -> `LeaseNotYours` -> `RecordNotHeld`
  (taking `pocket_key` where step 2 so ruled).
- `crates/pachinko` serves single publish at `PUT /records/{*name}` (splitting at the last
  literal `/`, refusing `%2F` and `%2f` on the raw path, and refusing
  `PUT /pockets/.../records/...` with `404`), adds no `name` field to any JSON body or
  reply, takes `pocket_key` on the `ack` / `nack` body and answers a missing or
  mismatched one as step 2 settled, refuses the whole
  `POST /records` batch with `400 bad_request` on any `InvalidRecordName` row before any
  row applies, and updates `loadgen/` (passing `just test-loadgen`).
- S020 and the new `InvalidRecordName` scenarios are registered in
  `docs/reference/testing.md` and pass in `just test` and `just python-double`.
- Verification was rerun and requoted at the commit after checkpoint T60-3's fixes.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

```bash
set -o pipefail
just check-docs; echo "exit $?"
just check-specs; echo "exit $?"
just analyse-specs; echo "exit $?"
just check-quint; echo "exit $?"
just verify-quint; echo "exit $?"
# decision 0030 exists and is registered in both files (each exit 0)
if test -f docs/decisions/0030-record-names-and-put-route.md; then echo "exit 0"; else echo "exit 1"; fi
rg -c -F '0030-record-names-and-put-route.md' docs/decisions/README.md; echo "exit $?"
rg -c -F '0030-record-names-and-put-route.md' docs/manifest.yml; echo "exit $?"
# positive control: historical/prior-art mentions of /pockets/ still exist in tickets/ or prior-art.md (exit 0)
rg -l -F '/pockets/' docs/explanation/prior-art.md tickets/T53-pockets-as-object-storage.md; echo "exit $?"
# zero matches in crates/libpachinko, crates/pachinko/src, loadgen/, README.md, http-api.md and test-and-debug.md (the if line must print "exit 0");
# the listing after the changelog check shows crates/pachinko/tests/ and CHANGELOG.md, where the hand-back names each hit as a negative 404 test or BREAKING "moved from" entry
out=$(rg -n -F '/pockets/' crates/libpachinko crates/pachinko/src loadgen README.md docs/reference/http-api.md docs/how-to/test-and-debug.md); rc=$?; printf '%s\n' "$out"
if [ "$rc" -eq 1 ] && [ -z "$out" ]; then echo "exit 0"; else echo "exit 1"; fi
# the stale changelog sentence naming the old route as current is gone (exit 1 -> "exit 0"); at the base it matches CHANGELOG.md:241
# shellcheck disable=SC2016
rg -n -F '/records/{record_key}` is `{"rank"' CHANGELOG.md; if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
# every remaining /pockets/ match in CHANGELOG.md or crates/pachinko/tests is the new BREAKING "moved from" entry or a negative 404 assertion
rg -n -F '/pockets/' CHANGELOG.md crates/pachinko/tests; echo "exit $?"
just test; echo "exit $?"
just test-loadgen; echo "exit $?"
just python-double; echo "exit $?"
just check; echo "exit $?"
status_out=$(git status --short) && [ -z "$status_out" ]; echo "exit $?"
```

## Hand-back notes

## Open points

- **Allium 3.6.1 guard form for string segment and UTF-8 byte-length rules** (such as a
  black-box predicate in `requires` guards and entity invariants; stopping at step 2
  rather than falling back to prose if every trialled guard form fails `just check-specs`)
  is trialled at step 1 and confirmed with the maintainer at step 2 before editing the
  module.
- **Library key constructor infallibility vs fallible helpers and `InvalidRecordName`
  fields** (preserving `LeaseNotActive` -> `LeaseNotYours` -> `RecordNotHeld` on `ack` and
  `nack`) is confirmed at step 2.
- **Exact HTTP batch precheck ordering, malformed percent escapes (`%zz` / `%GG`), decoded
  literal `"%2F"` keys, `PUT /records/` (`404` vs `400`), and `BATCH_ENVELOPE_BYTES` (`88`
  -> `90`)** are confirmed at step 2.
- **Quint domain and mutant coverage for `InvalidRecordName`** under `quint/verify.txt`'s
  `max-steps=5` budget is confirmed at step 2 against `T52` and `T48`'s merged model.
- **`pocket_key` on `ack` / `nack` (Round 3):** whether it is required, what a missing,
  mismatched or malformed one answers and where in `LeaseActionRefusals`, and whether the
  specification, the Quint model, the library and the double carry it, are confirmed at
  step 2.
