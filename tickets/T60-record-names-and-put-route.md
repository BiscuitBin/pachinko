---
id: T60
title: "Land slash-delimited record names, InvalidRecordName and PUT /records/{*name} across decision 0030, the specification, Quint model, library, service, double and catalog (T53, ruled)"
status: done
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
| `scripts/shell_fences.py`, `scripts/tests/test_shell_fences.py`, `tickets/CONVENTIONS.md` §11, `docs/decisions/0028-ci-quint-exempt-paths.md`, `docs/reference/quality-gates.md` | shared, own lines, added at the hand-back | Remove T68's temporary exemption for this ticket and the three sentences that name it |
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
   `just check-quint`, and `just verify-quint` when `just quint-needed` prints
   `verify-quint=true` (decision 0028, amended 2026-12-15).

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
  and `just check-quint` and `just verify-quint` (owed when `just quint-needed` prints
  `verify-quint=true`; a reused run quotes both `CONVENTIONS.md` §11 verdicts) pass without
  lowering `quint/verify.txt`.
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
if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"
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

### Baseline (step 0)

Run by the manager at `9fd59fc` (base `origin/quint-spec`, before any edit):

- `just initialize` (with `PATH="$HOME/.cargo/bin:$PATH"`): `exit 0`.
- `just check`: `exit 0`; last line: `All checks passed and the worktree is unchanged.` It ran
  while `just initialize` was still downloading Apalache into the ignored `.quint/`, which no
  gate in `just check` reads.

### Stop 1 rulings (maintainer, 2026-12-15)

Put by the manager through the question dialog, after adversarial review T60-1 (below) and an
alignment read by `gemini-4-neon-high` (Antigravity, file reads only). Where this section and
the "Stop 1 draft" below differ, this section holds; the draft is kept as history.

- **Q1, the specification's form.** Options: "Guard + 4 invariants (Recommended)", "Guard + 3
  invariants", "Guard only". **Answer: "Guard + 4 invariants (Recommended)".** Shown with it:
  no stored record, superseded entry, dead letter or pocket ever has a bad name; "The pocket
  rule is defined through the record rule, so the grammar is written once"; 44 to 48 invariants.
- **Q2, a `pocket_key` other than the lease's pocket.** Options: "404 record_not_held
  (Recommended)", "New refusal, 409 wrong_pocket". **Answer: "404 record_not_held
  (Recommended)".** Shown with it: the lease checks run first, a malformed pocket key gets the
  same answer as a wrong one, and the message quotes both keys sent.
- **Q3, which layers check it.** Options: "Every layer (Recommended)", "HTTP service only".
  **Answer: "Every layer (Recommended)".** Shown with it: the specification's `Ack` and `Nack`,
  the library, the double and the service; the Quint model has no ack yet, so QM06 gets a note.
- **Q4, the library's name check.** Options: "Checker that says which rule broke
  (Recommended)", "Checker returning true or false", "A validated RecordName type". **Answer:
  "Checker that says which rule broke (Recommended)".** Shown with it: a public function
  returning an error enum; `Queue::publish` still refuses with `InvalidRecordName` carrying just
  the two keys; `PocketKey` and `RecordKey` still accept any text.
- **Q5, the wire details, put as a veto.** Options: "Accept all (Recommended)", "Change
  something". **Answer: "Accept all (Recommended)".** The list accepted:
  - `PUT /records/{*name}` checks body size, then JSON and rank, then the name, then base64,
    payload size and equal rank. A bad name is 400 `bad_request`.
  - `POST /records` checks every row's name after the row limit, before any base64 and before
    any row applies.
  - A broken percent escape (`%GG`) or a segment that is not UTF-8 is 400.
  - A key whose text is literally `%2F` is valid.
  - `PUT /records/` answers a 400 JSON error, not an empty 404.
  - `pocket_key` is required on ack and nack, 400 if missing.
  - `BATCH_ENVELOPE_BYTES` goes from 88 to 90.
  - The `http` crate drops a bare `#` and what follows before the service sees the path, so the
    handbook tells callers to send `%23`.
- **Q6, Rust's `PublishError::EqualRank`.** Not asked for by the ticket. Options: "Add it in T60
  (Recommended)", "Leave it as it is". **Answer: "Add it in T60 (Recommended)".** It gains
  `pocket_key`, as the double and the model already carry, and `Refusal::from_publish` no longer
  needs the pocket beside the error.
- **Q7, catalog rows and files.** Options: "Both rows and all files (Recommended)", "One combined
  row, all files". **Answer: "Both rows and all files (Recommended)".** S116 and S117, 113 to 115
  scenarios, and every file Question 6 of the draft lists under these rulings. Not
  `.github/workflows/ci.yml`: a change of shard count is a new Stop.
- **Q8, the Quint domain.** Options: "Name pairs (Recommended)", "4 x 4 grid", "Valid names
  only". **Answer: "Name pairs (Recommended)".** Shown with it: the nine valid names, one of
  them now a folder path, and three bad pairs, one for each way to fail (a bad pocket, a bad
  record, two good keys too long together); 47 to 51 properties and 32 to 35 mutants; the rank is
  shown to be checked before the name; "If any CI job nears 20 minutes, I stop and ask you."
  Measured by the manager on one machine at 5 steps, one run each, on a scratch draft over
  `5732561` (`just verify-quint-part`, the whole canary and the shard):

  | Pass shard | Base | Name pairs | 4 x 4 grid |
  | --- | --- | --- | --- |
  | 3 of 22 | 365 s | 397 s | 293 s |
  | 4 of 22 | 233 s | 262 s | 232 s |
  | 17 of 22 | 405 s | 451 s | 519 s |

  Shard 17 is the dearest of the three. Recent CI runs took 637 to 1,002 s on their slowest pass
  job, so a rise of 11% gives 706 to 1,116 s against the limit of 1,200 s, and 28% gives 815 to
  1,285 s. One run each, so rough; the new mutants and the other 19 shards were not timed.
- **Q8 again, after review T60-2 (2026-12-15).** The third name pair did not test what the
  maintainer had been told: its key `long` is in no valid name, so the model could not tell it
  from a bad key (`T60-2q` `B02`). Asked which repair to land, the maintainer answered: "What is
  the most correct model, and what would be considered best practice for Quint and in general
  formal methods regardless of runtime?  Once we have an answer to that, then we can start to
  evaluate the impact on runtime and whatnot." The answer, reached apart by the manager, Codex
  (`gpt-6.2-sol`) and Neon (`gemini-4-neon-high`), neither shown the manager's view: the Allium
  has a black box, so the model keeps it open and checks the queue against every validity
  relation over its keys, as Apalache's page on parameters describes
  (`https://apalache-mc.org/docs/apalache/parameters.html`). Then, with timings, options: "Any
  validity rule (Recommended)", "Name pairs, with a/b + k2", "Name pairs as approved".
  **Answer: "Any validity rule (Recommended)"**, in place of the name pairs. Shown with it: any
  set of valid names picked at the start and never changed, 125 of them over 3 x 3 keys; and one
  stated assumption, a pocket key valid with some record key is also valid with `x`, written
  into the specification's comment and tested in Rust and Python.

  | Pass shard, one run, 5 steps | Base | Any validity rule | Name pairs |
  | --- | --- | --- | --- |
  | 3 of 22 | 365 s | 397 s | 397 s |
  | 4 of 22 | 233 s | 207 s | 262 s |
  | 17 of 22 | 405 s | 411 s | 451 s |

- **Q9, the mutants (2026-12-15).** Options: "Nine (Recommended)", "Keep the three". **Answer:
  "Nine (Recommended)".** The three of Q8, and: `PublishNewKey` skips the name check, each key is
  judged separately, the two keys are swapped, a valid name is refused, the assumption about `x`
  is dropped, and a superseded entry stores a bad name. 33 to 42 mutants, in the 4 shards the
  base has. A re-shard stays a new Stop.

### Adversarial review T60-1 (the Stop 1 draft, at `5732561`)

Codex, `codex exec -m gpt-6.2-sol -c model_reasoning_effort=high -s read-only`, both lenses
`exit 0` with no usage limit. Triage by the manager, who wrote neither the draft nor the
reviews; verdicts in `ai_tmp/review/T60-1/verdicts.md` (not committed). Every finding is valid,
`C01` in part. What each asks of the steps still to come:

- `B01` (high): the name pass covers every row before any payload check and before any row
  reaches the owner, because `publish_each` in `crates/pachinko/src/actor.rs` keeps the rows
  before a hard refusal. Test: row 1 with bad base64 and row 2 with a bad name answers the name;
  valid row 1 and bad row 2 lands nothing; an `equal_rank` row with a bad-name row refuses all.
  Deserialization stays fail-fast, so an earlier schema error can come before a later rank error.
- `B02`, `C03` (high): reword `RecordNotHeld` in `LeaseActionRefusals` over the submitted pair
  (the lease holds no record for that pocket key and record key in its held set), and qualify the
  Ack and Nack header comment and `@guarantee MarksStandHoweverLeaseEnds`, which promise a repeat
  success or `MarkConflict`, to a record named by its own pocket. S117 sends the record key the
  lease does hold, with another well-formed pocket, for ack and nack, over an unmarked and a
  marked record, and asserts the mark and the expiry unchanged. `Marked` keeps its fields.
- `B05`: `valid_pocket_key(pocket_key)` is defined as `valid_record_name(pocket_key, "x")`,
  stated by reference, with no second copy of the grammar and no 1,022 as a rule of its own. An
  idle pocket can still have shed entries; it can also have none, and that is the case
  `PocketKeyValid` covers.
- `B06`: the validator takes borrowed strings, allocates nothing and returns which rule broke.
  In the double, a key that has no UTF-8 encoding (a lone surrogate) answers `InvalidRecordName`
  and not `UnicodeEncodeError`.
- `B03`, `C08`: axum's `OriginalUri` needs its `original-uri` feature, which this workspace turns
  off. Use the `Uri` extractor and read the path after `BoundedJson`. `PUT /records` is 405
  before any body check, and a wrong content type answers before the name does.
- `B04`: read `Uri::path()`, split on the literal `/` keeping empty segments, refuse `%2F` and
  `%2f`, decode each segment once, strictly, then run the library's check. Test `%2E` and
  `%2E%2E` segments, `%00`, overlong UTF-8 (`%C0%AF`), `;`, `+`, and a query string, which is
  not part of the name.
- `C04`: a message quotes the two keys as two escaped values and never joins them with `/`:
  (`a/b`, `c`) and (`a`, `b/c`) must not print alike.
- `C05`, `B08`: name before equal rank has no reachable state where both apply, so neither the
  model nor S116 claims to prove that order; rank before name does overlap and gets the mutant.
  On the wire it is shown across two rows of one batch.
- `C07`: inserting a guard renumbers the tags after it. The new guard takes `.2` in the five
  Publish rules, so each old `.N` with N of 2 or more becomes `.N+1` (25 tags: 21 in `publish.rs`,
  2 in `settle.rs`, 2 in `expiry.rs`). In `AckMarksRecord`, `AckRepeats`, `NackMarksRecord` and
  `NackRepeats` the pocket guard takes `.4`, so old `.4` to `.6` become `.5` to `.7` (20 tags: 16
  in the library's `settle.rs`, 4 in the service's `http.rs`).
- `C09`: an option not taken. `C01`: the second refusal was put as going past the ruling of one.
- `C10`: also move the 16-byte payload case in the `config.rs` tests from 111 and 112 to 113 and
  114 and the comment that derives 368, and add `pocket_key` to the exact-cap ack body in
  `crates/pachinko/tests/batch_publish.rs` and to T54's ack and nack unknown-field cases.
- `B09`: `loadgen/src/client.rs` and the test helpers percent-encode each pocket segment and the
  record key on its own. Publish a name with reserved characters by one route and see it as the
  same record by the other.
- `B10`: the floor's text says it fits the shortest valid names.
- `C11`: counts move to 48 invariants, 115 scenarios and 21 `wire` scenarios. S116 keeps a URI
  that yields no name (`%FF`) apart from the domain's refusal. `test_coverage.py` reads Python
  tags only, so a missing Rust tag for S116 or S117 does not fail it: check by hand.
- `C12`, for the audit below: T47 added `queue` to `Pull` and `Tick` too, and `Deployment`
  provides `Start()`; the files have 1,811 and 1,993 lines; the refusal sentence's "and nothing
  else" is of 2026-12-12.
- `C02`, `C06`, `B07`, `C13`: applied to the questions, the timing and the baseline above.

### The Allium trial, run by the manager (at `5732561`)

Each candidate below applied alone, then 1A with 5c-A together: `just check-specs`,
`just analyse-specs` and `just plan-spec pachinko` each `exit 0`, no diagnostics, no findings.
Obligations: 272 before; 281 with 1A or 1A-top; 280 with 1B; 276 with 5c-A; 285 with 1A and 5c-A.
1A adds `invariant.Pocket.PocketKeyValid`, `invariant.Record.RecordNameValid`,
`invariant.SupersededRecord.SupersededRecordNameValid` and
`invariant.DeadLetter.DeadLetterRecordNameValid`.

Negative controls on 1A, each applied alone and restored: an unknown field
(`valid_record_name(pocket.nosuch, key)`), a wrong arity (`valid_record_name(pocket.key)`) and an
unbound name (`valid_record_name(pocket_key, recordkey)`) all pass both checks with `exit 0`. A
pass shows only that the form parses. That it says the right thing rests on reading it.

### Step 1 live-tree audit (at `9fd59fc`)

Read against `9fd59fc2ea0d539300681f47bf717619d8dc1d7a` (`ticket/t60-record-names-and-put-route`, holding merged `T46`, `T47`, `T48`, `T50`, `T51`, `T52`, `T54`, `T55`, `T56`, and `T36`), superseding the `504de39` line numbers and pre-merge statements in "What exists today" above:

- **Builder sandbox tools:** `git push --dry-run` succeeds (`Everything up-to-date`). Available: `cargo` (`1.99.1`, cold crate cache), `uv` (`0.13.9`), `python3` (`3.12.16`; direct `PACHINKO_DOUBLE_SUITE=recipe PYTHONPATH=double python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'` passes `Ran 329 tests in 0.946s`, `OK`). Not installed in sandbox: `just`, `pixi`, pinned Allium checker (`.tools/bin/allium`), pinned Quint CLI (`tools/quint/node_modules/.bin/quint`). Step 1's Allium trial was run by the manager at `5732561` (results recorded under "The Allium trial, run by the manager" above).
- **Specification (`docs/specs/pachinko.allium`, 1,811 lines, 33 rules, 44 invariants):**
  - `T47` added `queue` as the first argument of every trigger (`Publish`, `Pull`, `Ack`, `Nack`, `Renew`, `Release`, `Tick`) and `Start()` on `surface Deployment` (answered by `StartDeployment`).
  - `T48` added black-box `valid_rank(rank)` in Vocabulary (`lines 46-53`), `requires: valid_rank(rank)` as the first `requires` (`.1`) on all five `Publish` rules (`lines 521-673`), and four rank invariants (`RecordRankInRange` line 233, `HeldRankInRange` line 237, `SupersededRankInRange` line 285, `DeadLetterRankInRange` line 303).
  - `T52` landed `@guarantee PublishRefusals` (`lines 1556-1566`: `RankOutOfRange`, then `EqualRank`, closing with T51 Q9's `"A refusal tells the caller its name and the arguments that identify what it refused, and nothing else."`, whose `"and nothing else."` ending was decided on 2026-12-12), `@guarantee LeaseActionRefusals` (`lines 1652-1665`: `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld`, `MarkConflict`, with the same closing sentence), and `let lease = Lease{id: lease_id}` + `requires: exists lease` on all seven lease rules (`lines 867-1035`).
  - Existing `rule-failure` obligation tags affected if guards are inserted:
    - Publish rules: 5 `.1` tags on `Rank` in `crates/libpachinko/src/ids.rs:117-121` (unchanged); 25 `.2`..`.6` tags across `crates/libpachinko/tests/queue/publish.rs` (21), `settle.rs` (2), and `expiry.rs` (2) shift by `+1` when `requires: valid_record_name(pocket_key, record_key)` is placed at `.2`.
    - `Ack`/`Nack` rules: 42 tag lines across `crates/libpachinko/tests/queue/lease.rs` (14), `settle.rs` (24), and `crates/pachinko/tests/http.rs` (4); the 20 `.4`..`.6` tags across `settle.rs` (16) and `http.rs` (4) shift to `.5`..`.7` when `requires: pocket.key = pocket_key` is placed at `.4`.
- **Quint model (`quint/pachinko.qnt`, 1,993 lines; `quint/verify.txt`):**
  - 11 rules, 47 properties, 11 witnesses, 32 mutants; `quint/verify.txt` sets `pachinko_walk max-steps=5`, `pass-shards=22`, `mutant-shards=3` (26 CI legs in `.github/workflows/ci.yml`; counts printed in `docs/how-to/work-with-the-specs.md:58-60`).
  - `T52` gave `Answer` (`lines 164-174`) four named refusal variants (`RankOutOfRange`, `EqualRank`, `LeaseNotActive`, `LeaseNotYours`), `publishRefusal` (`lines 386-395`), and appended `PublishRefusals_EqualRank` (#45), `LeaseActionRefusals_LeaseNotActive` (#46), and `LeaseActionRefusals_LeaseNotYours` (#47) (`lines 1851-1932`). Shards 4–22 hold 2 properties each, so appending new properties after #47 preserves existing shard positions.
  - `Ack` and `Nack` are not modelled yet (`Not yet modelled`, `lines 31-32`, deferred to `QM06`). No `quint/traces/`, `scripts/quint-traces.py`, `replay.rs`, `trace.rs`, or `test_replay.py` exist on `9fd59fc`.
- **Rust library, service, `loadgen`, and `double/`:**
  - `crates/libpachinko`: `Rank(i64)` cannot hold an out-of-range rank, so `RankOutOfRange` beating `InvalidRecordName` is tested on the wire, in `double/`, and in `quint/pachinko.qnt`, not in `crates/libpachinko`.
  - `crates/pachinko/Cargo.toml` does not depend on `percent-encoding`.
  - `crates/pachinko/tests/http.rs` is at 996/1,000 code lines against `rustqual.toml`'s `[tests] file_length = 1000` (`docs/reference/testing.md:192-194` directs splitting before the limit); new T60 wire tests therefore belong in a new `crates/pachinko/tests/record_names.rs` file (with `docs/project/repository-map.md:113` updated). `crates/pachinko/src/http.rs` is at 396/500 code lines before `#[cfg(test)]`; extracting raw-URI parsing and strict percent-decoding to `crates/pachinko/src/http/record_name.rs` keeps `http.rs` below `rustqual.toml`'s ceilings.
  - `loadgen/src/workloads.rs:275` calls `client.ack(&lease_id, &id, key)?` inside `Pull::Batch` (which already carries `pocket_key`) and must pass `&pocket_key` once `SettleBody` gains `pocket_key`.
  - `double/`: `double/tests/test_coverage.py:80-82` asserts `SCENARIO_COUNT = 113` (`S001`–`S115` with `S009`–`S010` gap; next free id is `S116`), `RULE_COUNT = 33`, `INVARIANT_COUNT = 44`; lines 195–208 enforce that `provides` arguments match `when:` arguments in `docs/specs/pachinko.allium`.
  - Scenario `S020` sits at `crates/libpachinko/tests/queue/publish.rs:286` (`\0` in `record_key`), `crates/pachinko/tests/http.rs:280` (`/` in `record_key` and `%2F` in `pocket_key`), and `double/tests/test_publish.py:280` (`\0` in `record_key`); no other test uses literal keys violating the new rules.
  - `docs/reference/configuration.md` batch envelope prose moved to `lines 38-43` (from 28–33).
  - `docs/decisions/README.md:101` reserves `0030` for `T60` (`0030 is reserved by T60`); update that line when writing decision `0030`.
  - Fresh `/pockets/` scan at `9fd59fc`:
    - `crates/pachinko/src/http.rs`: lines 95, 357, 480, 703, 745, 754
    - `crates/pachinko/src/serve.rs`: line 437
    - `crates/pachinko/tests/batch_publish.rs`: lines 101, 341, 603, 622, 647
    - `crates/pachinko/tests/binary.rs`: line 390
    - `crates/pachinko/tests/http.rs`: lines 92, 419, 912
    - `loadgen/src/client.rs`: lines 22, 127, 320
    - `README.md`: line 123
    - `docs/how-to/test-and-debug.md`: line 88
    - `docs/reference/http-api.md`: line 24
    - `CHANGELOG.md`: line 377 (Verification comment cites line 241; the ``rg -n -F '/records/{record_key}` is `{"rank"' CHANGELOG.md`` check still matches line 377)
    - Historical / decision files (dated pointers to decision `0030`): `docs/explanation/prior-art.md` (lines 513, 566, 660, 663) and `docs/decisions/0027-no-joining.md` (line 101).

### Stop 1 draft

Base commit: `9fd59fc2ea0d539300681f47bf717619d8dc1d7a` (`ticket/t60-record-names-and-put-route`, holding merged T46, T47, T48, T50, T51, T52, T54, T55, T56 and T36). Nothing below asks to reopen any point fixed by T53's 2026-12-10 ruling (Rounds 1–3): `PUT /records/{*name}` split at last literal `/`, raw-path `%2F`/`%2f` refused, record-name grammar and 1,024-byte cap with no normalisation, split JSON fields with no `name` field, `ack`/`nack` gaining `pocket_key`, flat internal `pocket_key` storage under one queue and decision 0023's single pocket order, `InvalidRecordName` between `RankOutOfRange` and `EqualRank` in `PublishRefusals`, `400 bad_request` whole-batch precheck on `POST /records`, and decision `0030` amending `0025` and `0027`.

Before relaying Question 1 and Question 5c to the maintainer, the manager runs the `MANAGER TO RUN` Step 1 Allium 3.6.1 trial above (`just plan-spec pachinko` before/after, `just check-specs`, `just analyse-specs`) and Review T60-1.

#### Question 1 (Open detail 1): Allium 3.6.1 representation of the record-name rules and entity invariants

Evidence from `9fd59fc`:

- Allium 3 has no UTF-8 byte-length or string-splitting operator, and supports free-standing pure black-box functions (`allium-skill-reference/allium/language-reference.md:1233-1253`), already used by T48 for `valid_rank(rank)` (`docs/specs/pachinko.allium:47-51`).
- At T48 STOP 1 (2026-12-10), the maintainer chose: define `valid_rank(rank)` once in Vocabulary, place `requires: valid_rank(rank)` first on all five `Publish` rules, and add entity invariants on every rank-bearing entity (`RecordRankInRange`, `HeldRankInRange`, `SupersededRankInRange`, `DeadLetterRankInRange`).
- Four entities hold keys on `9fd59fc`: `Pocket` (`key: String`, line 163), `Record` (`pocket: Pocket`, `key: String`, lines 216–217), `SupersededRecord` (lines 277–278), and `DeadLetter` (lines 295–296). Because `PublishIntoNewPocket` requires `pocket_key + "/" + record_key <= 1,024` UTF-8 bytes with a non-empty `record_key` (>= 1 byte), no `Pocket` can ever be created with a `key` longer than 1,022 UTF-8 bytes; an idle or empty parked `Pocket` has zero `Record`, `SupersededRecord`, or `DeadLetter` rows, so only an invariant on `Pocket` itself constrains it.
- Placing `requires: valid_record_name(pocket_key, record_key)` directly after `requires: valid_rank(rank)` (`.2` on all five `Publish` rules) mirrors `@guarantee PublishRefusals` (`RankOutOfRange` -> `InvalidRecordName` -> `EqualRank`). Existing `rule-failure.<PublishRule>.1` tags in `crates/libpachinko/src/ids.rs:117-121` stay unchanged; 26 `.2`..`.6` tags shift by `+1` across `crates/libpachinko/tests/queue/publish.rs` (22), `settle.rs` (2), and `expiry.rs` (2).
- Existing invariants traversing `r.pocket.<field>` (`OutstandingOnlyWhileLeased`, `MarkedPocketHasNoExpiries`, `docs/specs/pachinko.allium:1416-1428`) are top-level `for` invariants, whereas entity-scoped invariants read direct fields of `this`. The manager's trial tests both entity-scoped `valid_record_name(pocket.key, key)` (Candidate 1A) and top-level `for` fallback (Candidate 1A-top).

Options and costs:

- **1A (Recommended):** Define `valid_pocket_key(pocket_key)` (one or more non-empty `/` segments, <= 1,022 UTF-8 bytes, no NUL/CR/LF, no `.`/`..` segment, no normalisation) and `valid_record_name(pocket_key, record_key)` once under Vocabulary (`Pocket` and `Record`), place `requires: valid_record_name(pocket_key, record_key)` second (`.2`) on all five `Publish` rules, and add four invariants (`PocketKeyValid`, `RecordNameValid`, `SupersededRecordNameValid`, `DeadLetterRecordNameValid` — entity-scoped if Allium 3.6.1 accepts Candidate 1A, otherwise top-level `for` for the three record-bearing entities via Candidate 1A-top). Update Publish header prose, `EveryDropIsVisible`, and `NothingLostWhileHeld` to include `valid_record_name`.
  - *Merits:* Complete parity with T48's four rank invariants; constrains every key-bearing entity including idle pockets with no records or shed entries; gives `double/`, Rust's invariant walk, and (under Q4) Quint explicit checks and positive controls for stored key validity.
  - *Cost:* Raises invariant count from 44 to 48; adds `valid_pocket_key` alongside `valid_record_name`; shifts 26 Publish `rule-failure` tags; adds `crates/libpachinko/tests/queue/fixture.rs`, `double/tests/test_invariants.py`, and `docs/project/repository-map.md` to `Files touched`.
- **1B:** Define `valid_record_name(pocket_key, record_key)` only, place `requires: valid_record_name(pocket_key, record_key)` second (`.2`) on all five `Publish` rules, and add three invariants (`RecordNameValid`, `SupersededRecordNameValid`, `DeadLetterRecordNameValid`), omitting `PocketKeyValid`.
  - *Merits:* Single black-box predicate; no derived 1,022-byte pocket-key bound.
  - *Cost:* Leaves an idle pocket with zero records/shed entries unconstrained by any state invariant; still shifts 26 tags and touches the same invariant-checker files (44 -> 47 invariants).
- **1C:** Place `requires: valid_record_name(pocket_key, record_key)` second (`.2`) on all five `Publish` rules only; add no state invariants.
  - *Merits:* Keeps invariant count at 44; no edits to invariant positive controls.
  - *Cost:* Breaks symmetry with T48's rank invariants and leaves stored entity keys unchecked by the invariant suites.

Recommendation for Question 1: **1A** (using whichever of Candidate 1A or Candidate 1A-top passes the manager's Allium 3.6.1 trial).

#### Question 2 (Open detail 2): `libpachinko` key types, validation helper, and `InvalidRecordName` fields

##### 2a. Key constructor boundary and public validation helper

Evidence from `9fd59fc`:

- The 1,024-byte limit bounds the combined name `pocket_key + "/" + record_key`, so `PocketKey` and `RecordKey` cannot enforce the full rule independently.
- On `ack` and `nack`, decision 0025's `LeaseActionRefusals` order requires an invalid `record_key` (and under 5c-A, an invalid `pocket_key`) to reach `LeaseNotActive` -> `LeaseNotYours` -> `RecordNotHeld` rather than failing key construction beforehand.
- `crates/pachinko/src/http/batch.rs` must precheck every batch row's `(pocket_key, record_key)` before sending the batch to the owner actor; without a public helper in `libpachinko`, `crates/pachinko` would duplicate domain validation rules outside the library.

Options and costs:

- **2a-A (Recommended):** Keep `PocketKey::new` and `RecordKey::new` infallible `String` wrappers (updating docstrings to note publish validation and `ack`/`nack` refusal ordering); validate in `Queue::publish` returning `Err(PublishError::InvalidRecordName { ... })` before `EqualRank` and before any clock read; and export pure validation helpers at the crate root: `pub fn is_valid_record_name(pocket_key: &PocketKey, record_key: &RecordKey) -> bool`, `pub const MAX_RECORD_NAME_BYTES: usize = 1024`, and (if Q1 picks 1A) `pub fn is_valid_pocket_key(pocket_key: &PocketKey) -> bool`.
  - *Merits:* Single source of truth for the domain rules in `libpachinko`; zero allocation on validation; `crates/pachinko` batch and single-PUT routes call the library directly; `Queue::publish` enforces and tests `PublishError::InvalidRecordName` at runtime; preserves `LeaseActionRefusals` ordering on `ack`/`nack`.
  - *Cost:* Adds 2–3 public crate-root items (`docs/reference/api.md`, `crates/libpachinko/README.md`, `docs/explanation/architecture.md`, doctests).
- **2a-B:** Keep `PocketKey`/`RecordKey` infallible for `ack`/`nack`, but introduce a fallible validated `RecordName` type that `Publication` requires.
  - *Merits:* Makes invalid names impossible to construct on a `Publication`.
  - *Cost:* Removes `InvalidRecordName` from `Queue::publish` (shifting refusal onto construction, breaking `Publication`'s split fields, and preventing runtime refusal testing in `Queue::publish` and the Rust invariant walk).
- **2a-C:** Keep `PocketKey`/`RecordKey` infallible and validate only inside `Queue::publish` with no public validation helper.
  - *Merits:* No new crate-root functions.
  - *Cost:* Forces `crates/pachinko/src/http/batch.rs` either to duplicate record-name rules outside `libpachinko` (drift risk) or to send invalid batches through the owner channel before rejecting them.

Recommendation for 2a: **2a-A**.

##### 2b. Carried fields of `InvalidRecordName` in Rust, `double/`, and Quint

Evidence from `9fd59fc`:

- `@guarantee PublishRefusals` (`docs/specs/pachinko.allium:1562-1566`) closes with T51 Q9's rule (2026-12-10): `"A refusal tells the caller its name and the arguments that identify what it refused, and nothing else."`
- In `double/pachinko_double/refusals.py` and `quint/pachinko.qnt`, `RankOutOfRange` and `EqualRank` carry `(pocket_key, record_key, rank)` (no payload). In `crates/libpachinko/src/error.rs`, `PublishError::EqualRank` carries `{ key: RecordKey, rank: Rank }` (omitting `pocket_key`; `crates/pachinko/src/http.rs:245` passes `&pocket_key` separately in `Refusal::from_publish`).
- For `InvalidRecordName`, the invalid value is the pair `(pocket_key, record_key)` (a failure can sit in `pocket_key`, `record_key`, or their combined 1,024-byte length), while `rank` has already passed `valid_rank(rank)` and plays no role in name validity. Even with carried fields strictly `{ pocket_key, record_key }`, `Display` (and HTTP `400 bad_request`'s `message`) can still describe which syntax rule failed from pure inspection of the caller's own keys without leaking queue state or adding extra refusal fields.

Options and costs:

- **2b-A (Recommended):** Carry `(pocket_key, record_key)` only: `PublishError::InvalidRecordName { pocket_key: PocketKey, record_key: RecordKey }` in Rust, `InvalidRecordName(pocket_key: str, record_key: str)` in `double/`, and `InvalidRecordName({ pocket_key: str, record_key: str })` in Quint (under Q4). Leave `PublishError::EqualRank { key, rank }` unchanged.
  - *Merits:* Exact match to T51 Q3/Q9 ("the arguments that identify what it refused, and nothing else"); uniform across Rust, `double/`, and Quint; `Display` / HTTP `message` remains helpful to callers without expanding the contract refusal shape.
  - *Cost:* Omits `rank` compared to `RankOutOfRange`/`EqualRank` in `double/` and Quint; callers cannot match on a structured reason enum in Rust.
- **2b-B:** Carry `(pocket_key, record_key, rank)` uniformly across all three publish refusals in `double/` and Quint, and `{ pocket_key, record_key, rank }` (or `{ pocket_key, record_key }`) in Rust.
  - *Merits:* Identical 3-field shape across all publish refusals in `double/` and Quint.
  - *Cost:* Carries `rank` even though `rank` played no part in the refusal, looser than T51 Q9.
- **2b-C:** Carry `(pocket_key, record_key, reason: RecordNameViolation)` in Rust while keeping `(pocket_key, record_key)` in `double/` and Quint.
  - *Merits:* Programmatic violation matching for Rust callers.
  - *Cost:* Adds a public violation enum outside T51 Q9's `"and nothing else"`, creating a Rust-only refusal payload not present in the specification or `double/`.

Recommendation for 2b: **2b-A**.

#### Question 3 (Open detail 3): Wire check order, percent-decoding, decoded `"%2F"`, `PUT /records/`, and `BATCH_ENVELOPE_BYTES`

##### 3a. `PUT /records/{*name}` wire mapping and check order

Evidence from `9fd59fc`:

- T53 Round 2 Q2 ruled `400 bad_request` for `InvalidRecordName` on `POST /records`; `PUT /records/{*name}` needs the matching wire mapping and check order.
- In `crates/pachinko/src/http.rs:481-485`, `publish` runs `BoundedJson<PublishBody>` with `path: Result<Path<...>, PathRejection>`. Replacing `Path` with infallible `OriginalUri` (or `Uri`) ensures `BoundedJson<PublishBody>` runs first, so `--max-body-bytes` (`413`) and JSON / unknown-field / `RankOutOfRange` (`400`) precede raw URI path checks (so `PUT /records/a/%FF` with an oversized body answers `413 body_too_large`, and out-of-range rank + invalid name answers `RankOutOfRange`).
- Proposed order on `PUT /records/{*name}`:
  1. `--max-body-bytes` -> `413 body_too_large`
  2. JSON shape, `#[serde(deny_unknown_fields)]`, `rank: i64` (`RankOutOfRange`) -> `400 bad_request`
  3. Raw URI path check (`%2F`/`%2f` refused, per-segment percent-decoding per 3b, UTF-8 check, split at last literal `/`, `InvalidRecordName`) -> `400 bad_request`
  4. Base64 `payload` decode -> `400 bad_request`
  5. `--max-payload-bytes` -> `413 payload_too_large` (row 1)
  6. Queue owner -> `200 {"outcome": ...}` or `409 equal_rank`

Options and costs:

- **3a-A (Recommended):** Confirm `400 bad_request` on `PUT /records/{*name}` and the 6-step order above (raw URI / `InvalidRecordName` after `BoundedJson` and before base64 / `--max-payload-bytes`).
  - *Merits:* Enforces `RankOutOfRange` -> `InvalidRecordName` -> `EqualRank`; guarantees `413 body_too_large` on oversized bodies even with invalid percent-encoding in the path; aligns step-for-step with `POST /records` (3e-A).
  - *Cost:* None beyond reading `OriginalUri` instead of `Path` in `publish`.
- **3a-B:** Check raw URI / `InvalidRecordName` after base64 and `--max-payload-bytes` (only inside `Queue::publish`).
  - *Merits:* Single check site inside `Queue::publish` for non-URI name rules.
  - *Cost:* Splits raw-URI rejection (before base64) from domain name rejection (after base64 and payload size), and diverges from `POST /records` where `InvalidRecordName` precedes base64 and payload size.

Recommendation for 3a: **3a-A**.

##### 3b. Malformed percent escapes on `PUT /records/{*name}` (`%`, `%2`, `%zz`, `%GG`)

Evidence from `9fd59fc`:

- `crates/pachinko/Cargo.toml` does not depend on `percent-encoding`. Permissive decoding (passing invalid `%GG` through literally) violates RFC 3986 section 2.1 and silently aliases `PUT /records/a/k%GG` with `PUT /records/a/k%25GG` (both storing `record_key = "k%GG"`).

Options and costs:

- **3b-A (Recommended):** Strict two-hex-digit per-segment percent-decoding in `crates/pachinko` (no new crate dependency), refusing any `%` not followed by two ASCII hex digits with `400 bad_request` so `k%GG` never aliases `k%25GG`.
  - *Merits:* Conforms to RFC 3986; prevents silent key aliasing; surfaces client encoding bugs immediately; zero dependency cost (invariant 9).
  - *Cost:* Small pure-Rust decoder (~25 lines) and unit/wire tests.
- **3b-B:** Permissive decoding leaving malformed `%` escapes as literal characters.
  - *Merits:* Accepts unescaped literal `%` in raw URLs.
  - *Cost:* Violates RFC 3986 and silently aliases `k%GG` with `k%25GG`.

Recommendation for 3b: **3b-A**.

##### 3c. Decoded literal `"%2F"` inside a key

Evidence from `9fd59fc`:

- T53 Round 2 Q1 / T53-2 B9 scoped `%2F`/`%2f` rejection to the raw `PUT /records/{*name}` request path (where `%2F` would smuggle `/` past route splitting). A key whose decoded UTF-8 text literally contains `%2F` (sent as `"x%2Fy"` in `POST /records`, or percent-encoded once as `PUT /records/a/x%252Fy`, whose raw path has `%252F`, not `%2F`) contains no `/`, NUL, CR, LF, or dot segment.

Options and costs:

- **3c-A (Recommended):** Confirm that decoded keys containing literal `"%2F"` / `"%2f"` are valid across library, double, `POST /records` (`"x%2Fy"`), and `PUT /records/a/x%252Fy` (only raw-path `%2F`/`%2f` on `PUT` is refused, and nothing is double-decoded).
  - *Merits:* Clean boundary between HTTP URI encoding and domain key text; lossless round-trip of valid UTF-8 strings containing `%`.
  - *Cost:* Explicit test cases on `POST /records` and `PUT /records/a/x%252Fy`.
- **3c-B:** Also forbid literal `"%2F"` / `"%2f"` in decoded keys in the domain rules.
  - *Merits:* Removes visual similarity between decoded keys and raw URI escapes in logs.
  - *Cost:* Leaks HTTP percent-encoding syntax into the transport-independent specification and adds an arbitrary three-character ban beyond T53's ruling.

Recommendation for 3c: **3c-A**.

##### 3d. `PUT /records/` (trailing slash, empty `{*name}` tail)

Evidence from `9fd59fc`:

- `matchit` 0.8.4 matches `{*name}` only on a non-empty tail (`PUT /records` hits `POST /records` and answers `405 Method Not Allowed`). Without an explicit `/records/` route, `PUT /records/` answers an empty-body `404 Not Found`. `matchit` 0.8.4 supports registering `/records`, `/records/`, and `/records/{*name}` together without shadowing any non-empty record name.

Options and costs:

- **3d-A (Recommended):** Register `.route("/records/", put(publish))` so `PUT /records/` runs `BoundedJson<PublishBody>` first (preserving `413` / `RankOutOfRange`) and then answers structured JSON `400 bad_request` for the empty record name.
  - *Merits:* Consistent, helpful caller experience — `PUT /records/`, `PUT /records/a/`, `PUT /records//`, and `PUT /records/receipt.pdf` all return structured JSON `400 bad_request` instead of an empty non-JSON `404 Not Found` that looks like a missing endpoint; shadows no non-empty tail.
  - *Cost:* One extra `.route("/records/", put(publish))` line; `GET /records/` and `POST /records/` answer `405 Method Not Allowed` instead of `404 Not Found` (standard HTTP for a routed path with an unsupported method).
- **3d-B:** Leave `/records/` unrouted so `PUT /records/` answers `matchit`'s empty `404 Not Found`.
  - *Merits:* One fewer route registration; `GET`/`POST /records/` remain `404`.
  - *Cost:* Callers interpolating an empty name into `PUT /records/{name}` receive an empty `404` (and bypass `BoundedJson`'s `413` check) rather than a JSON `400 bad_request`.

Recommendation for 3d: **3d-A**.

##### 3e. `POST /records` whole-request check order

Evidence from `9fd59fc`:

- Current check table (`docs/reference/http-api.md:225-232`): (1) `--max-body-bytes` (`413`), (2) JSON deserialization (`400`, including unknown fields and `rank: i64` `RankOutOfRange`, naming serde 0-based `records[n]`) and empty `records` (`400`), (3) `--max-batch-rows` (`413`), (4) base64 `payload` across all rows (`400`, 1-based `row N:`), (5) `--max-payload-bytes` across all rows (`413`, 1-based `row N`).

Options and costs:

- **3e-A (Recommended):** Insert `InvalidRecordName` across all rows (`400 bad_request`, naming 1-based `row N:`) directly after `--max-batch-rows` and before base64 `payload`: `--max-body-bytes` -> JSON/unknown-fields/`RankOutOfRange` (`records[n]`) -> empty `records` -> `--max-batch-rows` -> `InvalidRecordName` (`row N:`) -> base64 `payload` (`row N:`) -> `--max-payload-bytes` (`row N`) -> owner (`200 {"outcomes": [...]}` with per-row `equal_rank`).
  - *Merits:* Enforces `RankOutOfRange` -> `InvalidRecordName` -> `EqualRank`; enforces O(1) `--max-batch-rows` cap before any O(N) per-row scan; runs cheap name validation before base64 decoding; mirrors `PUT /records/{*name}` (3a-A) and the existing 1-based `row N` convention.
  - *Cost:* One row-validation pass in `crates/pachinko/src/http/batch.rs` and one table row in `docs/reference/http-api.md`.
- **3e-B:** Put `InvalidRecordName` before `--max-batch-rows` (immediately after empty `records`).
  - *Merits:* Groups all `400` checks ahead of `413 too_many_rows`.
  - *Cost:* Scans all rows of an oversized batch before rejecting it for exceeding `--max-batch-rows`.

Recommendation for 3e: **3e-A**.

##### 3f. `BATCH_ENVELOPE_BYTES` (`88` -> `90`)

Evidence from `9fd59fc`:

- `crates/pachinko/src/config.rs:23-27` and `docs/reference/configuration.md:38-43` set `BATCH_ENVELOPE_BYTES = 88` from `{"records":[{"pocket_key":"","record_key":"","rank":-9223372036854775808,"payload":""}]}` (88 bytes; minimum `--max-body-bytes` at defaults = `1,398,192`). Once both keys must be non-empty (`"a"` and `"k"`), the shortest valid 1-row batch with the longest rank literal is 90 bytes (minimum `--max-body-bytes` at defaults = `1,398,194`).

Options and costs:

- **3f-A (Recommended):** Update `BATCH_ENVELOPE_BYTES` from `88` to `90` (and minimum default `--max-body-bytes` from `1,398,192` to `1,398,194`) in `crates/pachinko/src/config.rs` (including its unit test at lines 579–581) and `docs/reference/configuration.md`.
  - *Merits:* Keeps the startup check truthful: the floor guarantees that a real valid 1-row batch with a maximum-size payload and the longest rank literal actually fits inside `--max-body-bytes`.
  - *Cost:* Two-byte floor increase; updates one constant, one test, and one paragraph of `configuration.md`.
- **3f-B:** Keep `BATCH_ENVELOPE_BYTES = 88`.
  - *Merits:* Leaves the numeric constant unchanged.
  - *Cost:* Startup check underestimates the shortest valid 1-row batch by 2 bytes, letting an operator configure `--max-body-bytes 1398192` that cannot actually accept any valid 1-row batch carrying a max-size payload and `i64::MIN` rank.

Recommendation for 3f: **3f-A**.

#### Question 4 (Open detail 4): Quint model scope for `InvalidRecordName`

Evidence from `9fd59fc`:

- `quint/pachinko.qnt` (1,994 lines) has 11 rules, 47 properties, 11 witnesses, and 32 mutants (`quint/verify.txt`: `pachinko_walk max-steps=5`, `pass-shards=22`, `mutant-shards=3`, 26 CI legs).
- T52 Stop 1 Q1 (2026-12-12) ruled Option A: `Answer` carries one named variant per refusal in reach (`RankOutOfRange`, `EqualRank`, `LeaseNotActive`, `LeaseNotYours`), `publishRefusal` computes publish refusals in order, each refusal gets a two-way property read directly from `prev`, `last`, `fired`, and `answer` (through no `guard_` or `*Refusal` helper), and mutants verify both the refusal and precedence.
- Because `crates/libpachinko`'s `Rank(i64)` cannot represent an out-of-range rank, `RankOutOfRange` beating `InvalidRecordName` is proven only on the wire, in `double/`, and in `quint/pachinko.qnt`.
- Quint has no string-splitting or UTF-8 byte-length operators, so `valid_record_name(p, k)` in Quint must be modelled by set membership (`validPocketKeys`, `validRecordKeys`).
- Currently `pachinko_walk` has `pocketKeys = Set("a", "b", "c")` (3) and `recordKeys = Set("k0", "k1", "k2")` (3). Note `oldest` (`quint/pachinko.qnt:554`) folds over `range(0, recordKeys.size())`; using `range(0, validRecordKeys.size())` keeps `oldest` at 3 iterations even if `recordKeys` includes an invalid sentinel. Still, `StepPublish` and `PublishAnsweredByOneRule` range over `pocketKeys x recordKeys x ranks` (currently `3 x 3 x 6 = 54` tuples; `4 x 4 x 6 = 96` with one invalid pocket key and one invalid record key, `4 x 3 x 6 = 72` with one invalid key total).
- Under `pass-shards=22`, shards 1–3 hold 3 properties and shards 4–22 hold 2 properties, so appending new properties after property 47 (`LeaseActionRefusals_LeaseNotYours`) preserves every existing property's shard position without touching `.github/workflows/ci.yml` (re-sharding if a leg approaches 20 minutes at step 4 would be a separate Stop).
- `quint/pachinko.qnt` has no `Ack` or `Nack` yet (`Not yet modelled`, lines 31–32, deferred to `QM06`).

Options and costs:

- **4A (Recommended):** Model `InvalidRecordName` in full T52 style:
  - Add `InvalidRecordName({ pocket_key: str, record_key: str })` (matching Q2b) to `Answer`.
  - Parameterise `pachinko` with `validPocketKeys` / `validRecordKeys` (and `valid_record_name` / `valid_pocket_key`), and in `pachinko_walk` replace `"c"` with multi-segment `"a/b"` (`validPocketKeys = Set("a", "b", "a/b")`, `validRecordKeys = Set("k0", "k1", "k2")`), adding **one invalid pocket key** (`""`) and **one invalid record key** (`"bad/key"`).
  - Guard all four modelled `Publish` rules, `awaitsDeferBehindHeldVersion`, `PublishAnsweredByOneRule`, `ShedVersionIsQueued`, `UnansweredStepChangesNothing`, and update `publishRefusal` to `RankOutOfRange` -> `InvalidRecordName` -> `EqualRank` -> `NoAnswer`.
  - Append after property 47: `PublishRefusals_InvalidRecordName` (two-way, independent of `guard_*` and `publishRefusal`) plus the modelled Q1 entity invariants (`PocketKeyValid`, `RecordNameValid`, `SupersededRecordNameValid`, if Q1 picks 1A/1B).
  - Add mutants for: accepting an invalid name, answering `NoAnswer` instead of `InvalidRecordName`, and checking `InvalidRecordName` before `RankOutOfRange` (proving precedence).
  - Record in `docs/decisions/0022-quint-model-of-the-queue.md` that `QM10` and `QM12` compare `InvalidRecordName` in replays (matching T52 Q1b, without editing QM tickets) and update `docs/how-to/work-with-the-specs.md` counts. Manager times all shards at step 4; stop if any leg nears 20 minutes.
  - *Merits:* Consistent with T52 Stop 1 Q1; formally verifies `RankOutOfRange` -> `InvalidRecordName` -> `EqualRank` precedence, both invalid `pocket_key` and invalid `record_key` paths, multi-segment `"a/b"` as a flat key, and that invalid names never enter state.
  - *Cost:* Widens `pocketKeys` (3 -> 4) and `recordKeys` (3 -> 4) (`PublishAnsweredByOneRule` 54 -> 96 tuples); adds 1–4 properties and ~3–4 mutants; carries CI timing risk (measured by manager at step 4; re-sharding `ci.yml` would be a separate Stop); adds `docs/how-to/work-with-the-specs.md` to `Files touched`. Set membership abstracts the UTF-8/segment grammar itself (noted in `Not yet modelled`).
- **4B:** Same as 4A, but add only **one** invalid key total (for example `recordKeys = Set("k0", "k1", "k2", "bad/key")`, keeping `pocketKeys = Set("a", "b", "a/b")` size 3).
  - *Merits:* Smaller branching factor (`72` vs `96` tuples) while still formally checking `InvalidRecordName`, `RankOutOfRange` -> `InvalidRecordName` -> `EqualRank` precedence, and multi-segment `"a/b"`.
  - *Cost:* Does not exercise an invalid `pocket_key` with a valid `record_key` in Apalache (so `PocketKeyValid` is less stressed); still requires step 4 timing and `work-with-the-specs.md` count update.
- **4C:** Keep `pachinko_walk` valid keys only (`pocketKeys = Set("a", "b", "a/b")`, `recordKeys = Set("k0", "k1", "k2")`) and record `InvalidRecordName` under `Not yet modelled`.
  - *Merits:* Zero impact on Apalache timing or shard counts.
  - *Cost:* Breaks T52 Stop 1 Q1's principle that `Answer` names every refusal in reach; Apalache checks neither `InvalidRecordName` nor `RankOutOfRange`-before-`InvalidRecordName`.

Recommendation for Question 4: **4A** (with **4B** as the agreed fallback only if the manager's step 4 timings show 4A threatens the 20-minute CI leg ceiling).

#### Question 5 (Open detail 5): `pocket_key` on `ack` / `nack` (T53 Round 3)

Round 3 ruling (2026-12-10, `tickets/T53-pockets-as-object-storage.md:1315`): `"option 2, gain pocket_key. Because that's a more guaranteed/safer/more-durable way to uniquely reference the thing that is being ack/nack-ed that will be more robust to future evolution of the service."`

##### 5a. Required or optional on `POST /leases/{lease_id}/ack` and `/nack`

Evidence from `9fd59fc`:

- `SettleBody` (`crates/pachinko/src/http/leases.rs:17-20`) carries `consumer_id` and `record_key` as required fields with `#[serde(deny_unknown_fields)]`; a missing field answers `400 bad_request`. The service has no users yet.

Options and costs:

- **5a-A (Recommended):** Required on both bodies (`{"consumer_id": "...", "pocket_key": "...", "record_key": "..."}`). A missing or non-string `pocket_key` answers `400 bad_request` from JSON deserialization before reaching the owner.
  - *Merits:* Enforces Round 3's durability guarantee on every caller from day one; catches omitted fields immediately; single clean schema with no optional-field fallback path.
  - *Cost:* Every wire caller (`loadgen`, HTTP tests) sends `pocket_key` on `ack` and `nack`.
- **5a-B:** Optional (`Option<String>` — checked when present, defaulted to the lease's pocket when omitted).
  - *Merits:* Allows callers to omit `pocket_key`.
  - *Cost:* Lets callers bypass Round 3's safeguard silently and creates a breaking migration if a future evolution ever needs `pocket_key` to disambiguate a record.

Recommendation for 5a: **5a-A**.

##### 5b. What a `pocket_key` other than the lease's pocket answers, and where it sits in `LeaseActionRefusals`

Evidence from `9fd59fc`:

- Under T50 (`@guarantee LeaseIdsNeverReused`), `lease_id` names at most one lease and thus at most one pocket, and both `pull` and `GET /consumers/{consumer_id}/lease` return `lease_id` beside `pocket_key`.
- Today `LeaseActionRefusals` checks: `LeaseNotActive` (`409 lease_not_active`) -> `LeaseNotYours` (`403 lease_not_yours`) -> `RecordNotHeld` (`404 record_not_held`) -> `MarkConflict` (`409 mark_conflict`).
- Under Round 3's rationale ("uniquely reference the thing that is being ack/nack-ed ... robust to future evolution of the service"), the thing being settled is the named record `(pocket_key, record_key)`. Even if a future evolution ever allowed one lease to span multiple pockets, the statement "record `(pocket_key, record_key)` is not held under this lease" (`RecordNotHeld`) remains true and requires no taxonomy change, whereas a refusal meaning "this lease is for a single different pocket" bakes 1-to-1 lease-to-pocket cardinality into the error contract.
- If `RecordNotHeld` (and `MarkConflict`) carry `(pocket_key, record_key)` (in Rust `LeaseActionError::RecordNotHeld { pocket_key, record_key }` and `MarkConflict { pocket_key, record_key }`, in `double/` `(action, consumer_id, lease_id, pocket_key, record_key)`), the error message names both parts of the unheld record (`record <pocket_key>/<record_key> is not held under this lease`) without leaking the lease's actual pocket or adding a fifth lease refusal.

Options and costs:

- **5b-A (Recommended):** Answer **`RecordNotHeld`** (`404 record_not_held`), keeping the four lease refusals and their order (`LeaseNotActive` -> `LeaseNotYours` -> `RecordNotHeld` -> `MarkConflict`). Update `RecordNotHeld` (and `MarkConflict` for uniformity when 5c-A carries `pocket_key` below the wire) to carry both `pocket_key` and `record_key` so the refusal identifies the full record name the caller sent, and nothing else (T51 Q9).
  - *Merits:* Keeps decision 0025's lease refusal list at four without adding a second new refusal beyond Round 2 Q2's `InvalidRecordName`; matches Round 3's framing (the named record `(pocket_key, record_key)` is not held under this lease); stays forward-compatible if a future evolution ever relaxes one-pocket-per-lease; reveals nothing of the lease's pocket while clearly echoing both keys the caller sent.
  - *Cost:* Does not programmatically distinguish "wrong `pocket_key` for this lease" from "right `pocket_key`, unheld `record_key`" via a separate HTTP error code (though the caller already has `pocket_key` from its pull batch / lease read).
- **5b-B:** Add a new fifth lease refusal (for example `WrongPocket` or `PocketMismatch`, `409 pocket_mismatch` or `400 bad_request`) placed between `LeaseNotYours` and `RecordNotHeld`, amending decision 0025's lease-action refusal list a second time.
  - *Merits:* Programmatically distinguishes a mismatched `pocket_key` from an unheld `record_key` in the same pocket.
  - *Cost:* Adds an eighth named refusal to decision 0025 (beyond Round 2 Q2's "one new refusal, `InvalidRecordName`"); hard-codes single-pocket-per-lease cardinality into the refusal contract; leaks whether the pocket matched separately from record membership.

Recommendation for 5b: **5b-A**.

##### 5c. Which layers carry `pocket_key` on `ack` / `nack`

Evidence from `9fd59fc`:

- `AGENTS.md` invariant 1: *"The specifications are the source of truth for behaviour."*
- Round 3's durability rationale applies to the domain contract itself, not only to HTTP JSON framing.
- Checking `pocket_key` solely in `crates/pachinko` while leaving `Queue::ack`/`Queue::nack` without `pocket_key` is structurally awkward: HTTP handlers do not hold the lease table, `Queue::lease_view(&consumer_id)` indexes by consumer rather than `lease_id`, and checking inside `actor.rs` ahead of `Queue::ack` would split `LeaseActionRefusals` across two layers (`actor.rs` enforcing a domain rule that `libpachinko` and `docs/specs/pachinko.allium` omit). Putting `pocket_key` in `Ack`/`Nack` keeps all four lease checks atomic and ordered inside `Queue::mark_held` right after `self.authorise(consumer_id, lease)?`.
- `quint/pachinko.qnt` does not model `Ack` or `Nack` yet (`Not yet modelled`, lines 31–32, deferred to `QM06`), so 5c-A adds no Quint rules now and only records the new parameter for `QM06` in the header comment and decision 0022.
- Note on `Marked`: `ensures: Marked(consumer: consumer, lease: lease, record_key: record_key, expires_at: ...)` already carries `lease: lease` (which carries `lease.pocket`, matching T51 Q8's ruling to keep `lease: lease` on `Renewed`, `Marked`, and `Released`). Keeping `Marked`'s fields unchanged avoids churning T51's answer emission; alternatively `Marked` could also name `pocket_key` if preferred.

Options and costs:

- **5c-A (Recommended):** Carry `pocket_key` through all domain layers below the wire: `docs/specs/pachinko.allium` (`Consuming`'s `provides` and `AckMarksRecord`, `AckRepeats`, `NackMarksRecord`, `NackRepeats` gaining `pocket_key` and `requires: pocket.key = pocket_key` at `.4`, keeping `Marked`'s `lease: lease` unchanged), `crates/libpachinko` (`Queue::ack` and `Queue::nack`), `double/` (`Queue.ack`, `Queue.nack`, `Ack`, `Nack`), `crates/pachinko`, and `loadgen/`. Record `Ack`/`Nack`'s `pocket_key` parameter for `QM06` in `quint/pachinko.qnt`'s `Not yet modelled` header and `docs/decisions/0022-quint-model-of-the-queue.md`.
  - *Merits:* Upholds invariant 1 (spec, library, double, and service all agree on behaviour); gives direct Rust library callers Round 3's durability guarantee; keeps `LeaseActionRefusals` atomic in `Queue::mark_held` with zero actor-layer workaround; lets `S117` cover `pocket_key` matching/mismatch across library, double, and wire.
  - *Cost:* Shifts `.4`..`.6` `rule-failure` tags on `Ack`/`Nack` rules (42 tag lines across `lease.rs`, `settle.rs`, and `http.rs`); updates `Queue::ack`/`Queue::nack` call sites across `crates/libpachinko/` and `double/tests/` (adds 12 files listed in Question 6 to `Files touched`).
- **5c-B:** Check `pocket_key` on the HTTP service wire alone (`crates/pachinko/src/http/leases.rs` + `actor.rs`), leaving `docs/specs/pachinko.allium`, `crates/libpachinko`, and `double/` without `pocket_key` on `ack`/`nack`.
  - *Merits:* Leaves `Queue::ack`/`Queue::nack` signatures, 42 `Ack`/`Nack` obligation tags, and `double/` tests untouched.
  - *Cost:* Violates invariant 1 (observable service behaviour absent from the specification and `double/`); denies Rust library callers Round 3's safety guarantee; forces `actor.rs` to inspect `lease_view` to simulate a refusal check outside `libpachinko`.

Recommendation for 5c: **5c-A** (keeping `Marked` with `lease: lease` unchanged, unless the maintainer wants `pocket_key` added to `Marked` too).

##### 5d. Whether record-name syntax rules apply to `pocket_key` (and `record_key`) on `ack` / `nack`

Evidence from `9fd59fc`:

- T60 Open detail 2 already states that an invalid `record_key` on `ack`/`nack` must reach `LeaseNotActive` -> `LeaseNotYours` -> `RecordNotHeld` under decision 0025. Because every active lease's pocket already holds a valid `pocket_key` (enforced on `Publish` and by `PocketKeyValid` under 1A), a syntactically invalid `pocket_key` can never equal any active lease's pocket.

Options and costs:

- **5d-A (Recommended):** No separate record-name syntax precheck on `ack` / `nack`. A malformed `pocket_key` (or `record_key`) enters `LeaseActionRefusals` normally: `LeaseNotActive` (`409`) -> `LeaseNotYours` (`403`) -> `RecordNotHeld` (`404`, or 5b's refusal).
  - *Merits:* Preserves decision 0025's `LeaseActionRefusals` order (an ended or foreign lease is always fenced before inspecting keys); treats `pocket_key` and `record_key` symmetrically on `ack`/`nack`.
  - *Cost:* None.
- **5d-B:** Refuse a syntactically invalid `pocket_key` on `ack`/`nack` with `400 bad_request` before lease checks.
  - *Merits:* Tells a caller immediately when a `pocket_key` breaks record-name syntax.
  - *Cost:* Breaks decision 0025's refusal order on ended or foreign leases and treats `pocket_key` differently from `record_key` on the same request body.

Recommendation for 5d: **5d-A**.

#### Question 6: New catalog scenarios (`S116`–`S117`) and files outside `Files touched`

Evidence from `9fd59fc`:

- `docs/reference/testing.md` holds 113 scenarios (`S001`–`S115` with the `S009`–`S010` gap; `SCENARIO_COUNT = 113` in `double/tests/test_coverage.py:80`). The next free scenario id is **`S116`**. Every `SNNN` row in `testing.md` must have a tagged test in `crates/libpachinko/` and in `double/tests/` (enforced by `double/tests/test_coverage.py`).
- `crates/pachinko/tests/http.rs` is at **996/1000** code lines against `rustqual.toml`'s `[tests] file_length = 1000` (`docs/reference/testing.md:192-194` directs splitting test files before the limit).
- `crates/pachinko/src/http.rs` is at **396/500** code lines before `#[cfg(test)]`; placing raw-URI parsing and strict percent-decoding in a private `crates/pachinko/src/http/record_name.rs` submodule keeps `http.rs` well under `rustqual.toml`'s 500-line and complexity bounds.
- `loadgen/src/workloads.rs:275` calls `client.ack(&lease_id, &id, key)?` and must pass `&pocket_key` once `SettleBody` gains `pocket_key`.
- `.github/workflows/ci.yml` and `docs/reference/quality-gates.md` are **not** requested here; if step 4 Quint timings require re-sharding, that will be a separate Stop.

Proposed catalog rows:

- **`S116`** (`edge`, `wire`, `decision:0030`): A publish with an invalid record name (`InvalidRecordName` — empty key or `/` segment, `/` in `record_key`, single-segment `PUT`, NUL/CR/LF, `.` or `..` segment, > 1,024 UTF-8 bytes, or raw-path `%2F`/`%2f`, malformed `%` escape, or non-UTF-8 on `PUT`) is refused after `RankOutOfRange` and before `EqualRank`, leaves state and `queue.latest` unchanged without reading the clock, and on `POST /records` refuses the whole batch with `400 bad_request` naming the 1-based row before any row applies; `RankOutOfRange` beating `InvalidRecordName` is pinned on the wire, in `double/`, and in Quint (`Rank(i64)` excludes out-of-range ranks in Rust).
- **`S117`** (`edge`, `wire`, `decision:0030`, under **5c-A**): An `ack` or `nack` carries `pocket_key` beside `consumer_id` and `record_key` (required on the wire, `400 bad_request` when missing); under the caller's active lease, a `pocket_key` other than the lease's pocket is refused as ruled at 5b and changes nothing (leaving `queue.latest` untouched without reading the clock), while a malformed `pocket_key` or `record_key` still answers `LeaseNotActive` -> `LeaseNotYours` -> 5b/`RecordNotHeld` in `LeaseActionRefusals` order. (If 5c-B is chosen instead, `S117` is omitted from the shared catalog because `double/` would not take `pocket_key`, and the `pocket_key` wire cases sit in `crates/pachinko/tests/record_names.rs`, while `S116` covers invalid `record_key` on `ack`/`nack`.)

Files outside `Files touched` requested for authorisation:

- *Unconditional (needed under every option):*
  - `loadgen/src/workloads.rs` (pass `&pocket_key` to `client.ack` at line 275)
  - `crates/pachinko/tests/record_names.rs` (new integration test file for T60 wire tests because `crates/pachinko/tests/http.rs` is at 996/1000 code lines)
  - `crates/pachinko/src/http/record_name.rs` (new private submodule for raw-URI `/records/{*name}` parsing and strict percent-decoding, keeping `http.rs` below `rustqual.toml`'s 500-line/complexity ceilings)
  - `docs/project/repository-map.md` (add `record_names.rs` at line 113, and update invariant count at line 117 if Q1 picks 1A or 1B)
- *Conditional on Q1 = 1A or 1B (new entity invariants):*
  - `crates/libpachinko/tests/queue/fixture.rs` (invariant helpers for the new key invariants)
  - `double/tests/test_invariants.py` (positive controls required by `double/tests/test_coverage.py`)
- *Conditional on Q4 = 4A or 4B (new Quint properties/mutants):*
  - `docs/how-to/work-with-the-specs.md` (property, mutant, and run counts at lines 58–60)
- *Conditional on Q5c = 5c-A (`pocket_key` on `Ack`/`Nack` below the wire):*
  - `crates/libpachinko/src/queue.rs`, `crates/libpachinko/src/queue/renew.rs`, `crates/libpachinko/benches/workloads.rs`
  - `crates/libpachinko/tests/queue/fixture.rs`, `crates/libpachinko/tests/queue/decay.rs`, `crates/libpachinko/tests/queue/identity.rs`
  - `double/tests/test_decay.py`, `double/tests/test_deferral.py`, `double/tests/test_endings.py`, `double/tests/test_expiry.py`, `double/tests/test_pull.py`, `double/tests/test_settle.py`

Options and costs:

- **6A (Recommended):** Approve rows `S116` and `S117` (matching Q5c) and add the unconditional plus ruling-matched conditional files above to `Files touched`.
  - *Merits:* Keeps `docs/reference/testing.md`, `rustqual.toml` file-length limits, `loadgen`, `repository-map.md`, and `work-with-the-specs.md` clean and accurate without workarounds.
  - *Cost:* Expands `Files touched` by 4 unconditional files plus up to 14 unique ruling-matched conditional files (2 under Q1, 1 under Q4, and 12 under Q5c with `crates/libpachinko/tests/queue/fixture.rs` shared between Q1 and Q5c).
- **6B:** Approve the unconditional and ruling-matched files, but fold all new scenarios into one row `S116` (no `S117`).
  - *Merits:* One catalog row instead of two (`SCENARIO_COUNT` 113 -> 114).
  - *Cost:* Bundles two unrelated surfaces (`Publishing`'s `InvalidRecordName` and `Consuming`'s `ack`/`nack` `pocket_key`) into a single scenario row.

Recommendation for Question 6: **6A**.

### Step 5 red-first tests (at `cbde52c`)

All three suites ran against `cbde52cbc48c08dc9344983d7cd45c3b0c7eef0f` before any library, service, or double implementation change and failed for the expected reasons.

Library (`cargo test --package libpachinko --all-features --locked --test queue invalid_record_names`, exit `101`):

```text
running 1 test
test publish::invalid_record_names_are_refused_without_changing_state_or_reading_the_clock ... FAILED

---- publish::invalid_record_names_are_refused_without_changing_state_or_reading_the_clock stdout ----

thread 'publish::invalid_record_names_are_refused_without_changing_state_or_reading_the_clock' (25299) panicked at crates/libpachinko/tests/queue/publish.rs:955:9:
expected refusal for ("", "k")

test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 145 filtered out; finished in 0.00s
```

Service wire suite (`cargo test --package pachinko --all-features --locked --test record_names`, exit `101`):

```text
running 5 tests
test ack_and_nack_check_pocket_key_after_lease_checks_over_http ... FAILED
test batch_publish_validates_every_record_name_before_base64_and_owner ... FAILED
test put_checks_body_cap_content_type_and_rank_before_record_name_and_base64 ... FAILED
test raw_uri_refusals_and_route_edges_answer_expected_statuses ... FAILED
test valid_multi_segment_and_reserved_record_names_work_across_put_and_batch ... FAILED

test result: FAILED. 0 passed; 5 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
```

Failures: `404` on `/records/...` routes (`ack_and_nack`, `put_checks`, `raw_uri_refusals`, `valid_multi_segment`) and `(200, Object {"outcomes": Array [String("created"), String("new_key")]})` instead of `(400, "bad_request")` on `POST /records` with invalid record names (`batch_publish`).

Python reference double (`PACHINKO_DOUBLE_SUITE=recipe PYTHONPATH=double python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`, exit `1`):

```text
Ran 335 tests in 1.016s

FAILED (failures=22, errors=5)
```

Errors and failures: `TypeError: Queue.ack() takes 4 positional arguments but 5 were given` and `Queue.nack()` on `S117`; `ImportError: cannot import name 'InvalidRecordName' from 'pachinko_double.exceptions'` on `S116`; `pachinko_double.exceptions` interface counts (`[11, 7, 13] != [11, 7, 14]`); missing invariant checks for `PocketKeyValid`, `RecordNameValid`, `SupersededRecordNameValid`, and `DeadLetterRecordNameValid`; and `test_coverage.py` reporting the 4 unregistered invariants and `S116`/`S117` not yet added to `docs/reference/testing.md` (`113 != 115`).

### Steps 5–7 local verification (at `b72032f`, after merging `origin/quint-spec` `8d88f5c`)

Run in the builder sandbox at `b72032fbb9ba947ba53f3fe7198fc01880ce1af2` (covering Review T60-2 fixes `b13a585`, Step 5 obligation-tag shift and red-first tests `da24c96`–`7ca3dd7`, Step 6 library/service/loadgen/double `3b3968c`–`5cd5bdd`, Step 7 handbook/READMEs/changelog `36f155f`, post-audit polish `132880a`–`fc5884d`, and merge commit `b72032f` bringing in `origin/quint-spec` at `8d88f5c` / `T72` object-only request bodies; `quint/`, `.github/workflows/ci.yml`, and `docs/how-to/work-with-the-specs.md` remain untouched relative to `origin/quint-spec` awaiting Q8):

- `T72` merge checks: `BoundedJson` (wrapping `JsonObject<T>`) stays on `PUT /records/{*name}` and `PUT /records/`; `BatchBody.records` stays `Vec<JsonObject<BatchRow>>`; `publish_array_body` (covering `/records/a/k` and `/records/`), `array_body_over_cap`, and `object_body_strictness` in `crates/pachinko/tests/batch_publish.rs` moved to `/records/a/k`; `ack_array_body` and `nack_array_body` send `["c1", "a", "k"]` in `SettleBody` field order (`consumer_id`, `pocket_key`, `record_key`); `docs/decisions/0030-record-names-and-put-route.md` states `T72` refuses positional arrays; `crates/pachinko/src/http.rs` is 461/500 code lines and `crates/pachinko/tests/http.rs` is 990/1,000 code lines; `Cargo.lock` and all `Cargo.toml` files are unchanged relative to `origin/quint-spec`.
- `cargo update --workspace --locked --offline` and `--manifest-path loadgen/Cargo.toml`: `exit 0`.
- `cargo fmt --all --check`, `--manifest-path loadgen/Cargo.toml`, and `--manifest-path fuzz/Cargo.toml`: `exit 0`.
- `cargo clippy --workspace --all-targets --all-features --locked -- -D warnings` and `--manifest-path loadgen/Cargo.toml`: `exit 0`.
- `cargo check --workspace --no-default-features --locked` and `--all-features --locked`: `exit 0`.
- `INSTA_UPDATE=no cargo test --workspace --all-features --locked -q`: `exit 0` (`libpachinko` unit `51 passed`, `tests/queue` `151 passed`, `tests/records_contract` `1 passed`; `pachinko` unit `88 passed`, `tests/batch_publish` `26 passed`, `tests/binary` `12 passed`, `tests/http` `31 passed`, `tests/record_names` `5 passed`; `libpachinko` doctests `124 passed` + `6 compile_fail passed`; `pachinko` doctests `26 passed`).
- `cargo test --doc --workspace --all-features --locked -q`: `exit 0` (`124` + `6` + `26` passed).
- `cargo test --doc --workspace --no-default-features --locked -q`: `exit 0` (`116` + `6` + `26` passed).
- `cargo test --manifest-path loadgen/Cargo.toml --locked -q`: `exit 0` (`19 passed`).
- `RUSTDOCFLAGS="-D warnings --cfg docsrs" cargo doc --workspace --no-deps --all-features --locked`: `exit 0`.
- `sh scripts/check-effects.sh`: `exit 0` (`libpachinko names none of 8 banned crates and uses none of 121 banned std APIs; the fixture trips every ban exactly once, and pachinko trips none.`).
- `PACHINKO_DOUBLE_SUITE=recipe PYTHONPATH=double python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`: `exit 0` (`Ran 335 tests in 1.009s`, `OK`; on sandbox Python `3.12.16`).
- `python3 -B -m unittest scripts/tests/test_ci_quint_exempt.py`: `exit 0` (`Ran 22 tests`, `OK`).
- `python3 -B scripts/diagrams.py --check`: `exit 0` (`compared 13 SVGs under docs/ with scripts/diagrams.py`).
- Verification greps and untouchables check:
  - `docs/decisions/0030-record-names-and-put-route.md` exists and is registered once each in `docs/decisions/README.md` and `docs/manifest.yml` (`exit 0`).
  - Positive control `/pockets/` matches `docs/explanation/prior-art.md` and `tickets/T53-pockets-as-object-storage.md` (`exit 0`).
  - Zero `/pockets/` matches in `crates/libpachinko`, `crates/pachinko/src`, `loadgen`, `README.md`, `docs/reference/http-api.md`, and `docs/how-to/test-and-debug.md` (`exit 0`).
  - Stale changelog sentence removed (`exit 0`); remaining `/pockets/` hits in `CHANGELOG.md` and `crates/pachinko/tests` are strictly the new `BREAKING: single publish moved from` entry (`CHANGELOG.md:344`) and the negative `404` assertion (`crates/pachinko/tests/record_names.rs:295`).
  - `git diff origin/quint-spec..HEAD -- quint/ .github/ docs/how-to/work-with-the-specs.md` is empty (`exit 0`).
  - Manual `C11` check: `scenario: S116` and `scenario: S117` sit on both the library owning tests (`crates/libpachinko/tests/queue/publish.rs:917`, `settle.rs:627`) and the wire tests (`crates/pachinko/tests/record_names.rs:190`, `437`), matching `docs/reference/testing.md`.
- Note on extra file touched under Q6: `crates/libpachinko/src/queue/pockets.rs` gained 1 line (`pocket_key: pocket_key.clone()`) to construct `PublishError::EqualRank { pocket_key, key, rank }`.

**MANAGER TO RUN** (tools not installed in builder sandbox):

- `just check` (covers `check-toolchain`, full `lock-check` including `fuzz/` and `pixi`, `lint` including `markdownlint`, `editorconfig-checker`, `typos`, `lychee` and `shell-fences`, `toml-check`, `clippy` including `fuzz/`, `metrics` via `rustqual`, `features` via `cargo-hack`, `coverage` >= 90% via `cargo-llvm-cov`, `deny`, `deps-unused`, `check-docs`, `check-agents`, `check-specs`, `analyse-specs`, `snapshots-check`, `check-quint`, and `check-clean`).
- `just test-loadgen`
- `just python-double` (verifies on pixi's Python >= 3.14).
- `just plan-spec pachinko` (confirm final obligation IDs against `docs/specs/pachinko.allium` after Review T60-2's `b13a585` edits).
- Q8 ruling for `quint/` (and `docs/how-to/work-with-the-specs.md` counts) before Step 4's Quint half and Step 8 / Review T60-3.

### Step 4 Quint half and bounded service error messages (at `5f02bce`)

Landed after pulling `b232e19` (`Q8 = Name pairs` ruling):

- `3775d6f` (`quint/pachinko.qnt`): added `const invalidRecordNames: Set[(str, str)]`, replaced `"c"` with `"a/b"` in `pachinko_walk`'s `pocketKeys`, set `invalidRecordNames = Set(("", "k0"), ("a", "bad/key"), ("a/b", "long"))`, added `valid_pocket_key`, `valid_record_name` and `publishNames` with comments stating the sets stand for the grammar and what is abstracted, added `// requires: valid_record_name(pocket_key, record_key)` to all four modelled publish guards, added `InvalidRecordName({ pocket_key, record_key })` to `Answer`, `UnansweredStepChangesNothing` and `publishRefusal` between `RankOutOfRange` and `EqualRank`, kept `PublishAnsweredByOneRule` and `ShedVersionIsQueued` free of `valid_record_name`, appended `PublishRefusals_InvalidRecordName` (two-way, through no `guard_` and not `publishRefusal`), `PocketKeyValid`, `RecordNameValid` and `SupersededRecordNameValid` after property 47 (the last three stating direct membership in `pocketKeys`, `recordKeys` and outside `invalidRecordNames` using nested `if` so Apalache counts one state invariant per property, with no call to `valid_pocket_key` or `valid_record_name`), noted `DeadLetterRecordNameValid` and `pocket_key` on `Ack`/`Nack` under `"Not yet modelled"` for `QM06`, and avoided claiming the model proves `InvalidRecordName` before `EqualRank`.
- `2676cba` (`quint/mutants/`): added `t60-publish-accepts-invalid-record-name.patch` (`RecordNameValid`), `t60-invalid-record-name-answers-no-answer.patch` (`PublishRefusals_InvalidRecordName`) and `t60-invalid-name-checked-before-rank.patch` (`PublishRefusals_RankOutOfRange`), and re-cut seven existing patches whose context moved (`qm05-zero-pull-batch`, `t48-drop-stale-accepts-out-of-range-rank`, `t48-publish-accepts-out-of-range-rank`, `t48-supersede-accepts-out-of-range-rank`, `t48-valid-rank-refuses-lower-endpoint`, `t52-equal-rank-answers-no-answer`, `t52-rank-out-of-range-answers-no-answer`).
- `8b7e62b`: updated `docs/how-to/work-with-the-specs.md` (`51 properties`, `35 mutants`, `69 runs, 1 receipt` whole, `90 runs, 26 receipts` in CI join), added the dated `2026-12-15 (T60)` note to `docs/decisions/0022-quint-model-of-the-queue.md` (including `QM10`/`QM12` comparing `InvalidRecordName`, `30` distinct targeted properties and `21` of `51` untargeted), marked `docs/decisions/0030-record-names-and-put-route.md` accepted in full with the Q8 ruling, removed `Q8 pending` from `docs/decisions/README.md`, added the Quint summary to `CHANGELOG.md`, and deleted the timed Quint draft diff from this ticket while keeping the Q8 ruling and timing table. `quint/verify.txt` and `.github/workflows/ci.yml` are untouched.
- `5f02bce`: added `BoundedKey` / `bounded_key` (`MAX_QUOTED_KEY_CHARS = 128`, truncating on UTF-8 char boundaries with `... (<n> bytes)`) and `invalid_record_name_message` in `crates/pachinko/src/http/record_name.rs`, bounded quoted keys in service error messages for bad-name (`PUT /records/{*name}`, `POST /records`, `Refusal::from_publish`), `equal_rank`, `record_not_held` and `mark_conflict` while keeping `crates/libpachinko`'s refusals carrying the full keys, updated `docs/reference/http-api.md` and `CHANGELOG.md`, and added unit tests plus wire test `long_keys_in_service_error_messages_are_bounded_over_http` in `crates/pachinko/tests/record_names.rs` (failed red before the implementation with `expected bounded error message, got 200115 bytes`).

Local verification in the builder sandbox at `5f02bce` (`5f02bce` full checks):

- `cargo fmt --all --check`, `--manifest-path loadgen/Cargo.toml`, `--manifest-path fuzz/Cargo.toml`: `exit 0`.
- `cargo clippy --workspace --all-targets --all-features --locked --offline -- -D warnings` and `--manifest-path loadgen/Cargo.toml`: `exit 0`.
- `cargo check --workspace --no-default-features --locked --offline` and `--all-features --locked --offline`: `exit 0`.
- `cargo test --workspace --all-features --locked --offline`: `exit 0` (`libpachinko` unit `51 passed`, `tests/queue` `151 passed`, `tests/records_contract` `1 passed`; `pachinko` unit `90 passed`, `tests/batch_publish` `26 passed`, `tests/binary` `12 passed`, `tests/http` `31 passed`, `tests/record_names` `6 passed`; `libpachinko` doctests `124 passed` + `6 compile_fail passed`; `pachinko` doctests `26 passed`).
- `cargo test --workspace --doc --no-default-features --locked --offline` (`116` + `6` + `26` passed) and `--all-features` (`124` + `6` + `26` passed): `exit 0`.
- `cargo test --manifest-path loadgen/Cargo.toml --locked --offline`: `exit 0` (`19 passed`).
- `RUSTDOCFLAGS="-D warnings" cargo doc --workspace --no-deps --all-features --locked --offline`: `exit 0`.
- `sh scripts/check-effects.sh`: `exit 0`.
- `PACHINKO_DOUBLE_SUITE=recipe PYTHONPATH=double python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`: `exit 0` (`Ran 335 tests in 1.546s`, `OK`).
- `python3 -B -m unittest scripts/tests/test_ci_quint_exempt.py`: `exit 0` (`Ran 22 tests in 16.402s`, `OK`).
- `python3 -B scripts/diagrams.py --check`: `exit 0` (`compared 13 SVGs under docs/ with scripts/diagrams.py`).
- Static mutant verification (`scripts/verify-quint-model.py mutants`, `cut --slugs` into 3 shards, `partition --slugs`, `patch-digests`, NUL-byte check, neutral `git apply --numstat`, neutral `git apply`, `cmp`): `35/35` patches apply cleanly with shard sizes `12/12/11`.
- Code-line counts: `crates/pachinko/src/http.rs` `467/500`, `crates/pachinko/src/http/record_name.rs` `100/500`, `crates/pachinko/src/http/batch.rs` `97/500`, `crates/pachinko/tests/record_names.rs` `483/1000`, `crates/pachinko/tests/http.rs` `990/1000`.
- `git diff origin/quint-spec..HEAD -- quint/verify.txt .github/workflows/ci.yml`: empty (`exit 0`).

**MANAGER TO RUN** (tools not installed in builder sandbox):

- `just check` (including `check-quint`, `check-docs`, `check-specs`, `analyse-specs`, `lint`, `metrics`, `coverage`, `features`, `deny`, `deps-unused`, `check-clean`).
- `just verify-quint` (or sharded `just verify-quint-part` across 26 parts + `just verify-quint-join`, verifying 51 properties, 11 witnesses, 35 mutants, 90 runs / 26 receipts in CI join or 69 runs / 1 receipt whole).
- `just test-loadgen` and `just python-double`.
- Adversarial review `T60-2` (Quint).

### Reviews T60-2 (Quint) and T60-3 fixes (at `9d35698`)

Landed on top of `9bec618` (merge of `origin/quint-spec` `5b9d347`: `QM23`, `T78`); `quint/`, `docs/decisions/0022-quint-model-of-the-queue.md` and `docs/how-to/work-with-the-specs.md` are untouched since `9bec618` while the Quint domain is back with the maintainer:

- `8beaf1a` (`crates/pachinko/src/http/record_name.rs`, `crates/pachinko/src/http.rs`): raised `BoundedKey` to quote every key whole up to `MAX_RECORD_NAME_BYTES` (`1,024` UTF-8 bytes, covering every valid key per ruling Q2) and cut only longer keys on a UTF-8 character boundary (`floor_char_boundary(MAX_RECORD_NAME_BYTES)`) followed by `... (<n> bytes)`, documented and tested worst-case `U+007F` escape expansion (6x in `message` / `<= 6,178` bytes per key, 7x in JSON / `<= 7,204` bytes per key), and clarified the `publish` handler's doc comment so `PUT /records/` explicitly runs body checks first and always answers 400 `bad_request`, never 200.
- `977b0d2` (`crates/pachinko/tests/record_names.rs`, `crates/pachinko/tests/http.rs`, `docs/reference/testing.md`): moved `S116`, `guarantee.PublishRefusals` and the five `rule-failure.<PublishRule>.2` tags onto the refused-publish wire tests (and off the accepted-publish helper), removed the single-publish name-before-equal-rank claim from the `S116` row, published a second key (`"k2 %2F+;"` -> `new_key`) in `S020`'s wire test (`crates/pachinko/tests/http.rs`, `995/1000` code lines), added wrong-pocket `ack` and `nack` over an already nacked record in wire `S117`, tested the 1,024-byte boundary, `.hidden`, `receipt.v1.pdf` and both `PUT`->`POST` and `POST`->`PUT` orders over `POST /records`, tested a two-row batch with row 1 bad name and row 2 out-of-range rank reporting `records[1]` / `i64`, tested malformed `record_key` under the right valid pocket (`("a/b", "bad/key")`) answering 409/403/404 in order, and updated wire bounded-message tests to verify whole quoting of valid 400-byte keys (`equal_rank`, `mark_conflict`) and `100,000`-byte `U+007F` replies within `MAX_TWO_KEY_MESSAGE_BYTES` (`12,612`) and `MAX_TWO_KEY_JSON_BYTES` (`14,664`).
- `9d35698` (`double/pachinko_double/model.py`, `double/tests/test_publish.py`, `README.md`, `docs/reference/http-api.md`, `docs/decisions/0030-record-names-and-put-route.md`, `CHANGELOG.md`): added early character-count exit (`len(pocket_key) + 1 + len(record_key) > MAX_RECORD_NAME_BYTES`) before splitting in `valid_record_name` with a `100,000`-segment test case, showed the pocket in the `ack` arrows at `README.md` lines 48, 65 and 97, qualified repeat and opposite-mark (`mark_conflict`) behaviour in `docs/reference/http-api.md` to a held record named by its own pocket, qualified the load-check floor to the shortest valid names (`"a"`, `"k"`), updated `docs/reference/http-api.md` and `CHANGELOG.md` for 1,024-byte whole quoting, and removed movable Quint property/mutant totals from `CHANGELOG.md` and `docs/decisions/0030-record-names-and-put-route.md` (stating T60 appends four properties and adds three mutants).

Local verification in the builder sandbox at `9d35698` (`9d35698007f708fb649d8b0169f2e03efd8b0a59`):

- `cargo fmt --all --check`, `--manifest-path loadgen/Cargo.toml`, `--manifest-path fuzz/Cargo.toml`: `exit 0`.
- `cargo clippy --workspace --all-targets --all-features --locked --offline -- -D warnings` and `--manifest-path loadgen/Cargo.toml`: `exit 0`.
- `cargo check --workspace --no-default-features --locked --offline` and `--all-features --locked --offline`: `exit 0`.
- `cargo test --workspace --all-features --locked --offline`: `exit 0` (`libpachinko` unit `51 passed`, `tests/queue` `151 passed`, `tests/records_contract` `1 passed`; `pachinko` unit `90 passed`, `tests/batch_publish` `26 passed`, `tests/binary` `12 passed`, `tests/http` `31 passed`, `tests/record_names` `6 passed`; `libpachinko` doctests `124 passed` + `6 compile_fail passed`; `pachinko` doctests `26 passed`).
- `cargo test --workspace --doc --no-default-features --locked --offline` (`116` + `6` + `26` passed) and `--all-features` (`124` + `6` + `26` passed): `exit 0`.
- `cargo test --manifest-path loadgen/Cargo.toml --locked --offline`: `exit 0` (`19 passed`).
- `RUSTDOCFLAGS="-D warnings" cargo doc --workspace --no-deps --all-features --locked --offline`: `exit 0`.
- `sh scripts/check-effects.sh`: `exit 0`.
- `PACHINKO_DOUBLE_SUITE=recipe PYTHONPATH=double python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`: `exit 0` (`Ran 350 tests in 1.144s`, `OK`).
- `python3 -B -m unittest discover -s scripts/tests -p 'test*.py'`: `exit 0` (`Ran 43 tests in 90.080s`, `OK`).
- `python3 -B scripts/diagrams.py --check`: `exit 0` (`compared 13 SVGs under docs/ with scripts/diagrams.py`).
- Code-line counts and 4-space indentation check: `crates/pachinko/src/http.rs` `467/500`, `crates/pachinko/src/http/record_name.rs` `98/500`, `crates/pachinko/tests/http.rs` `995/1000`, `crates/pachinko/tests/record_names.rs` `601/1000`, all `lead % 4 == 0`.
- `git diff 9bec618..9d35698 -- quint/ docs/decisions/0022-quint-model-of-the-queue.md docs/how-to/work-with-the-specs.md`: empty (`exit 0`).

**MANAGER TO RUN** (tools not installed in builder sandbox):

- `just check`
- `just test-loadgen`
- `just python-double`

### Q8 ("Any validity rule") and Q9 (nine `t60` mutants) landing (at `6859d22`)

Landed on top of `d248096`; the builder sandbox has no Quint CLI (`command -v quint` absent), so Quint typechecking (`just check-quint`) and Apalache verification (`just verify-quint` / sharded parts + join) are for the manager to run. `quint/verify.txt` and `.github/workflows/ci.yml` remain untouched relative to `origin/quint-spec`.

- `f506ac0` (`quint/pachinko.qnt`): replaced `const invalidRecordNames` with rigid `var validNames: Set[(str, str)]` drawn in `init` from `tuples(pocketKeys, recordKeys).powerset()` and filtered by `drawn.contains((n._1, "x"))` (documenting the `(p, k)` valid implies `(p, "x")` valid assumption and why every lawful relation — all 125 on `pachinko_walk` — is reached), kept unchanged on every `step`; dropped unused `lawfulNames`; set `valid_record_name(p, k) = validNames.contains((p, k))` and `valid_pocket_key(p) = valid_record_name(p, "x")`; set `pachinko_walk` to `pocketKeys = Set("a", "a/b", "x")` and `recordKeys = Set("x", "a", "k")` (`"a"` and `"x"` in both domains so swapped arguments show); documented grammar abstraction and what checks it in the header; added the `T60-2q` `C02` note that `PublishAnsweredByOneRule`'s temporary `awaitsDeferBehindHeldVersion` exception shares `valid_rank`; updated all five properties to read `validNames` directly.
- `60bf869` (`quint/mutants/`): re-cut the three Q8 `t60` mutants and eight existing patches whose context moved (`qm04-higher-rank-on-leased-pocket-shed-as-stale`, `qm05-zero-pull-batch`, `t48-drop-stale-accepts-out-of-range-rank`, `t48-publish-accepts-out-of-range-rank`, `t48-supersede-accepts-out-of-range-rank`, `t48-valid-rank-refuses-lower-endpoint`, `t52-equal-rank-answers-no-answer`, `t52-rank-out-of-range-answers-no-answer`), and added the six Q9 mutants: `t60-publish-new-key-accepts-invalid-record-name` (`RecordNameValid`), `t60-valid-record-name-judges-keys-separately` (`PublishRefusals_InvalidRecordName`), `t60-valid-record-name-swaps-keys` (`RecordNameValid`), `t60-valid-record-name-refuses-a-valid-name` (`PublishAnsweredByOneRule`), `t60-init-drops-valid-pocket-assumption` (`PocketKeyValid`) and `t60-supersede-stores-invalid-record-name` (`SupersededRecordNameValid`). All 42 patches pass static verification across 4 shards of `11`, `11`, `10` and `10` (32 distinct properties targeted, 19 of 51 untargeted).
- `41152ed` (`docs/specs/pachinko.allium`, `crates/libpachinko/src/ids.rs`, `double/tests/test_publish.py`): added one sentence at `valid_pocket_key` stating that `PocketKeyValid` rests on the assumption `(pocket_key, record_key)` valid implies `(pocket_key, "x")` valid and the grammar gives it because `"x"` is one byte; added deterministic property tests in `crates/libpachinko` (`ids::tests::valid_record_name_implies_valid_with_x_property`, 600 seeded proptest cases) and `double/` (`test_valid_record_name_implies_valid_with_x_property`, 900 seeded cases) covering long near-1,024-byte and multi-byte UTF-8 keys.
- `6859d22` (`docs/how-to/work-with-the-specs.md`, `docs/decisions/0022-quint-model-of-the-queue.md`, `docs/decisions/0030-record-names-and-put-route.md`, `CHANGELOG.md`): updated counts (`51` properties, `11` witnesses, `42` mutants in `4` shards of `11`, `11`, `10` and `10`; `76` runs and `1` receipt whole, `97` runs and `27` receipts in the CI join) and rewrote T60's `0022` notes and `0030` Q8/Q9 for the landed model, recording in one sentence that name pairs were ruled first and why review `T60-2` replaced them.
- Deleted the prototype diff section from this ticket while keeping the `"Q8 again"` ruling, timing table and `"Q9"` ruling.

Local verification in the builder sandbox at `6859d22` (`6859d22bafd32f84196f1fe94b5f42d453f0a805`):

- `cargo fmt --all --check`, `--manifest-path loadgen/Cargo.toml`, `--manifest-path fuzz/Cargo.toml`: `exit 0`.
- `cargo clippy --workspace --all-targets --all-features --locked --offline -- -D warnings` and `--manifest-path loadgen/Cargo.toml`: `exit 0`.
- `cargo check --workspace --no-default-features --locked --offline` and `--all-features --locked --offline`: `exit 0`.
- `cargo test --workspace --all-features --locked --offline`: `exit 0` (`libpachinko` unit `52 passed`, `tests/queue` `151 passed`, `tests/records_contract` `1 passed`; `pachinko` unit `90 passed`, `tests/batch_publish` `26 passed`, `tests/binary` `12 passed`, `tests/http` `31 passed`, `tests/record_names` `6 passed`; `libpachinko` doctests `124 passed` + `6 compile_fail passed`; `pachinko` doctests `26 passed`).
- `cargo test --workspace --doc --no-default-features --locked --offline` (`116` + `6` + `26` passed) and `--all-features` (`124` + `6` + `26` passed): `exit 0`.
- `cargo test --manifest-path loadgen/Cargo.toml --locked --offline`: `exit 0` (`19 passed`).
- `RUSTDOCFLAGS="-D warnings" cargo doc --workspace --no-deps --all-features --locked --offline`: `exit 0`.
- `sh scripts/check-effects.sh`: `exit 0`.
- `PACHINKO_DOUBLE_SUITE=recipe PYTHONPATH=double python3 -B -m unittest discover -s double/tests -t double -p 'test*.py'`: `exit 0` (`Ran 351 tests in 1.411s`, `OK`).
- `python3 -B -m unittest discover -s scripts/tests -p 'test*.py'`: `exit 0` (`Ran 43 tests in 63.809s`, `OK`).
- `python3 -B scripts/diagrams.py --check`: `exit 0` (`compared 13 SVGs under docs/ with scripts/diagrams.py`).
- Static mutant verification (`scripts/verify-quint-model.py mutants`, `cut --slugs` into 4 shards, `partition --slugs`, `patch-digests`, NUL-byte check, header/label check, neutral `git apply --numstat`, neutral `git apply`, `cmp`): `42/42` patches apply cleanly with shard sizes `11`, `11`, `10` and `10` (`32` distinct targeted properties, `19` of `51` untargeted).
- `crates/libpachinko/src/ids.rs`: `287/500` prod code lines, all `lead % 4 == 0`.
- `git diff origin/quint-spec..6859d22 -- quint/verify.txt .github/workflows/ci.yml`: empty (`exit 0`).

**MANAGER TO RUN** (no Quint CLI, Apalache, Allium checker or pixi in builder sandbox):

- `just check` (including `check-quint`, `check-specs`, `analyse-specs`, `check-docs`, `lint`, `metrics`, `coverage`, `features`, `deny`, `deps-unused`, `check-clean`)
- `just verify-quint` (or 27 `just verify-quint-part` runs + `just verify-quint-join`, verifying 51 properties, 11 witnesses, 42 mutants in 4 shards of 11/11/10/10, 76 runs / 1 receipt whole or 97 runs / 27 receipts in CI join)
- `just test-loadgen`
- `just python-double`

### Reviews T60-2 and T60-3 (checkpoints after steps 4 and 8)

All by Codex, `codex exec -m gpt-6.2-sol -c model_reasoning_effort=high -s read-only`, in both
lenses, each `exit 0` with no usage limit. §14 prints the same model today, so nothing is
substituted. Triage by the manager, which wrote neither the change nor the reviews, except that
it wrote the timed Quint drafts and the last fixes named below: every finding on those was taken
as valid or is listed here with its reason. Verdicts in `ai_tmp/review/` (not committed). No
review found a high finding, so no second round was owed; the Quint model had one because the
maintainer changed its design.

- **T60-2, decision 0030 and the specification, at `2c21240`.** 17 findings. Fixed in `b13a585`,
  among them that `ExpiryRecoversWithinTtl` promised an extension to a refused ack, that a 408 can
  still apply a batch, and the order in which the checker reports. Not taken: `C02` (the sentence
  on what a refusal tells is the maintainer's, T51 Q9, and decision 0030 names the fields) and
  `B04` (an accepted action moves `latest`, which `TimeNeverDecreases` already states).
- **T60-2, the Quint name pairs, at `9bec618`.** 5 findings. `B02` showed that the pair "too long
  together" tested nothing of its own, and went back to the maintainer ("Q8 again").
- **T60-3, the whole diff, at `9bec618`.** 14 findings. Fixed in `8beaf1a`, `977b0d2` and
  `9d35698`. `C01`: the manager had asked for long keys in messages to be cut at 128 characters,
  which broke Stop 1 Q2; a key is now quoted whole up to 1,024 bytes, so every valid key is, and
  only a longer one is cut. Not taken: `B02` (a Python `str` subclass whose `encode` lies is
  outside the double's contract).
- **The model that landed, at `837cf31`.** 7 findings. Codex counted the 125 lawful relations, the
  51 properties, the 42 mutants and the runs for itself, and found for each of the nine mutants a
  trace of at most two steps that breaks the property its header names. Fixed in `a4d9da2`: two
  comments, and two cases added to the Rust and Python grammar tests (two keys each valid in
  another name and too long only together; an empty record key whose bytes would fit). Not taken:
  `B01` (the `str` subclass again), `B02` and `B03` (a later edit that drops an input from
  `publishNames`, or lets a step change `validNames`, would weaken the model unseen; both are
  right as written, and reading them is what decision 0022 relies on for a domain).

- **The merge of T68 and the closing commits, `837cf31..ab9f0e3` (T60-4).** Asked for by the
  manager, because the last review came before that merge and these commits, the lint change
  among them, are its own. `exit 0`, no usage limit: 7 findings, none high. Both parents' lines
  survive the merge. Fixed: `R2` and `R3` (the gate and the second §11 verdict are quoted below
  at a later commit), `R4` (T68's other two lines for this ticket), `R5` (a merge cited by the
  wrong commit), `R6` (a test name that claimed too much) and `R7` (the double's test now shows
  that `ab` is a valid record key). Not fixed here: `R1`, under Open points.

### Verification (step 8)

At `a4d9da2`, after merging `origin/quint-spec` at `d20656a` (T68). `git fetch origin` and the
merges before it: `4e2e22e` (T69), `b72032f` (T72), `9bec618` (QM23, T78) and `fd5cf9f` (QM23's
notes). The block's `just verify-quint` line was rewritten to T68's conditional.

```text
a4d9da2
$ just check-docs
compared 13 SVGs under docs/ with scripts/diagrams.py
exit 0
$ just check-specs
allium check: 1 specifications, no diagnostics and no findings.
exit 0
$ just analyse-specs
allium analyse: 1 specifications, no diagnostics and no findings.
exit 0
$ just check-quint
check-quint: 21 helper test(s) passed
exit 0
exit 0
1
exit 0
1
exit 0
docs/explanation/prior-art.md
tickets/T53-pockets-as-object-storage.md
exit 0

exit 0
exit 0
CHANGELOG.md:354:- BREAKING: single publish moved from `PUT /pockets/{pocket_key}/records/{record_key}` to
crates/pachinko/tests/record_names.rs:320:            .raw_put("/pockets/a/records/k", "application/json", ok)
exit 0
$ just test
test result: ok. 26 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s

all doctests ran in 0.69s; merged doctests compilation took 0.42s
exit 0
$ just test-loadgen

test result: ok. 19 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s

exit 0
$ just python-double
----------------------------------------------------------------------
Ran 351 tests in 0.262s

OK
exit 0
```

In order after `just check-quint`: the record exists; it is named once in each index; the positive
control matches; no live page or source gives the old route; the stale changelog line is gone. The
two `/pockets/` lines left are the BREAKING entry and the test that the old route is 404.
`just python-double` ran 351 tests and `just plan-spec pachinko` lists 285 obligations (272
before).

The full Quint run, whole, in a detached worktree at the same commit:

```text
a4d9da2
$ just quint-needed tree HEAD
quint-needed: no changed paths
verify-quint=false
$ just verify-quint
verify-quint: pachinko_walk: 51 properties hold for 5 steps, in 22 pass runs
verify-quint: quint: verified in 4364 s: 1 instance, 51 properties, 11 witnesses, 42 mutants, 76 runs, 1 receipt
exit 0
```

It is the second run. The first, at the same commit, ended `exit 1` after the 22 pass runs and
five witnesses: `the Apalache server Quint launched on localhost:55064 could not bind`, for which
the recipe says to run it again. The commits after `a4d9da2` change documentation, tickets, one
Python test of the double and the shell-fence lint with its test, none of them a Quint input, so
the run stands for the later tree (`CONVENTIONS.md` §11; the second verdict is quoted next).

The closing tree. `67b8bd0` holds every change but this block, which its own commit adds and
which was gated again before the push:

```text
67b8bd0
$ just quint-needed tree a4d9da2
quint-needed: all 8 paths skipped (6 ci-exempt, 2 deferred to CI)
verify-quint=false
$ just test-ci-changes
Ran 61 tests in 28.345s
OK
$ just python-double
Ran 351 tests in 0.214s
OK
$ just check; echo "exit $?"
All checks passed and the worktree is unchanged.
exit 0
$ status_out=$(git status --short) && [ -z "$status_out" ]; echo "exit $?"
exit 0
```

### Handed back

- **T70** asks for the name of T60's multi-segment `PUT` test: it is in a file of its own,
  `crates/pachinko/tests/record_names.rs`, because `crates/pachinko/tests/http.rs` is at 995 of
  the 1,000 code lines `rustqual.toml` allows. T70's commands say `--test http`; they need
  `--test record_names`, or another test named there. `S020` in `tests/http.rs` also publishes
  multi-segment names by `PUT`.
- **QM06** adds ack and nack to the model with `pocket_key`, `RecordNotHeld` for another pocket and
  `DeadLetterRecordNameValid`. The header's "Not yet modelled" says so.
- **QM10 and QM12** compare `InvalidRecordName` too. A trace now has a validity relation the
  grammar need not produce: a replay maps each trace's valid and invalid names onto real ones.
- **T68's exemption is gone.** As its hand-back asked, `VERIFY_QUINT_EXEMPT_TICKETS` is removed
  from `scripts/shell_fences.py`, and its test now proves that a T60 file that is not `done` is
  linted like any other (red first: `AssertionError: 0 != 1`). `CONVENTIONS.md` §11, decision 0028 and
  `quality-gates.md` no longer name T60 as exempt.
- **T67** merges with 51 properties and 42 mutants if it lands second. T60 changed no shard count.
- **No number was taken** beyond decision 0030. T79 and T80 are free again.

## Open points

- **T68's lint, not T60's (`R1` of review T60-4).** `scripts/shell_fences.py` reads the `#` in
  `word\ #suffix; just verify-quint` as a comment and misses the call (reproduced by the
  manager). Codex also reports that it resets the quote state on each line. Both were there
  before T60, which only removed its own exemption. No ticket is written for it.

Each point this section listed before was ruled at Stop 1 ("Stop 1 rulings" above):

- the Allium guard form for the name rules: Q1, and the trial at `5732561`;
- the library's key constructors, the fallible checker and the fields of `InvalidRecordName`:
  Q4, and the order of the lease refusals Q2;
- the batch precheck order, malformed escapes, a decoded `%2F`, `PUT /records/` and
  `BATCH_ENVELOPE_BYTES`: Q5;
- the Quint domain and mutants: Q8, asked again after review T60-2, and Q9;
- `pocket_key` on `ack` and `nack`: Q2 and Q3.
