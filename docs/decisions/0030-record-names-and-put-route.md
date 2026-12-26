---
title: "Decision 0030: Slash-delimited record names, InvalidRecordName and PUT /records/{*name}"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_record_names]
requires: []
---

# Decision 0030: Slash-delimited record names, InvalidRecordName and PUT /records/{*name}

> **Status: accepted (ruled 2026-12-10 under `tickets/T53-pockets-as-object-storage.md`
> step 7, Rounds 1–3; open details Q1–Q8 ruled 2026-12-15 under
> `tickets/T60-record-names-and-put-route.md` Stop 1).** Amends
> [decision 0025](0025-caller-contract.md) (adding `InvalidRecordName` between
> `RankOutOfRange` and `EqualRank` in `Publishing`'s refusal guarantee, adding `pocket_key`
> to `Ack` and `Nack` under `RecordNotHeld`, and adding `pocket_key` to Rust's
> `PublishError::EqualRank`), [decision 0027](0027-no-joining.md) (replacing single publish
> `PUT /pockets/{pocket_key}/records/{record_key}` with `PUT /records/{*name}` while keeping
> `POST /records`) and [decision 0022](0022-quint-model-of-the-queue.md) (dated note for
> Q8's Quint model additions).

**Note, 2026-12-26 (amended by [decision 0037](0037-one-crate-one-queue.md)).** The
grammar, the route and the order of the refusals stand. The message of an invalid name
quotes both keys and no longer says which rule the name broke, `payload_too_large` and
`too_many_rows` are gone with their limits, and the Rust names below are the old
library's.

## Context

`tickets/T53-pockets-as-object-storage.md` researched how Amazon S3, Google Cloud Storage,
MinIO, SeaweedFS and Garage address containers, keys and `/`-delimited paths, recording
the evidence in [Prior art](../explanation/prior-art.md).

Before T60, [`pachinko.allium`](../specs/pachinko.allium) typed `Pocket.key`, `Record.key`,
`SupersededRecord.key` and `DeadLetter.key` as unbounded `String` values with no character,
segment or byte-length rules. On the wire, single publish used
`PUT /pockets/{pocket_key}/records/{record_key}` ([decision 0027](0027-no-joining.md)),
which forced callers to percent-encode `/` as `%2F` whenever a folder-style `pocket_key`
such as `my-bucket/2026/invoices` contained slashes, accepted an empty `pocket_key` while
rejecting an empty `record_key` with an empty `404 Not Found`, and capped encoded request
targets at 65,534 bytes (`414 URI Too Long`, the limit of the pinned `hyper` and `http`
crates rather than HTTP/1.1 itself), whereas batch `POST /records`, `crates/libpachinko`
and `double/` accepted empty keys, NUL bytes, `/` inside `record_key` and keys past
65,534 bytes.

In the service's router (`matchit` 0.8.4 under `axum` 0.8.9), catch-all parameters
(`{*name}`) are permitted only at the end of a route and match only a non-empty tail, so
`PUT /pockets/{*pocket}/records/{record}` cannot be registered; and `axum` percent-decodes
`Path` parameters after routing, so decoding before splitting on `/` would let `%2F`
smuggle a slash across the pocket/record boundary.

On 2026-12-10 the maintainer ruled Option C for both Reading 1a and folder-style pocket
keys across three rounds in `tickets/T53-pockets-as-object-storage.md`, keeping all six
bounding rulings and authorising `T60` to write this decision record. On 2026-12-15, after
adversarial review T60-1, the Allium 3.6.1 trial, Quint domain-timing measurements and
adversarial review T60-2, the maintainer ruled on all nine open details (Q1–Q9) in
`tickets/T60-record-names-and-put-route.md`.

## Decision

### Core contract (ruled 2026-12-10, `tickets/T53-pockets-as-object-storage.md` step 7)

- **Single-publish HTTP route (Rounds 1–2, 2026-12-10).** Single publish moves from
  `PUT /pockets/{pocket_key}/records/{record_key}` to `PUT /records/{*name}` (for example,
  `PUT /records/my-bucket/2026/invoices/receipt.pdf`), splitting `{*name}` at its **last
  literal `/`** into `pocket_key` and `record_key`. An encoded slash (`%2F` or `%2f`)
  anywhere in the raw request path is refused.
- **Record-name rules in the specification (Round 2 Q1, 2026-12-10).** `pocket_key` is one
  or more non-empty `/` segments; `record_key` is one non-empty segment (containing no
  `/`); the decoded full name `pocket_key + "/" + record_key` is at most `1,024` UTF-8
  bytes; NUL (`\0`), CR (`\r`), LF (`\n`) and any `/` segment equal to `.` or `..` are
  refused; nothing is normalised (no case folding, Unicode normalisation, trimming,
  `\`-to-`/` rewriting or dot-segment resolution).
- **Split JSON fields and `pocket_key` on `ack` / `nack` (Round 2 Q1 and Round 3,
  2026-12-10).** No JSON body or reply gains a `name` field. `POST /records` rows keep
  `pocket_key` and `record_key`; `pull` batch answers and `GET /consumers/{consumer_id}/lease`
  carry `pocket_key` once and each held record's `record_key`. `POST /leases/{lease_id}/ack`
  and `POST /leases/{lease_id}/nack` gain `pocket_key` beside `consumer_id` and
  `record_key` (Round 3: a safer and more durable way to uniquely reference the settled
  record, robust to future evolution of the service).
- **Flat internal storage and single pocket order (Round 2 Q1, 2026-12-10).** Internally
  `pocket_key` remains one flat string in a flat map under one queue and
  [decision 0023](0023-pocket-order.md)'s single queue-wide pocket order; no hierarchical
  directory tree is added.
- **Six bounding rulings stand (Round 1 Q3, 2026-12-10).** One queue per deployment;
  decision 0023's single pocket order; the existing domain vocabulary (`pocket`, `record`,
  `version`, `rank` — `"bucket"`, `"object"` and `"folder"` are not added as domain terms,
  and a rank is never called a version); decision 0025's named refusals and their relative
  order (amended only as recorded here); decision 0027's drop of joining and `POST /records`
  (amended only for the single-publish route); and the exclusions of persistence,
  authentication and live pocket/record listing.
- **One new named publish refusal, `InvalidRecordName` (Round 2 Q2, 2026-12-10).** Added
  to `Publishing`'s `@guarantee PublishRefusals` between `RankOutOfRange` and `EqualRank`,
  amending [decision 0025](0025-caller-contract.md). On `POST /records`, one bad row
  refuses the whole batch with 400 `bad_request` before any row applies, while `equal_rank`
  stays a per-row outcome inside 200 `{"outcomes": [...]}`.

### Open details (ruled 2026-12-15, `tickets/T60-record-names-and-put-route.md` Stop 1)

- **Q1, specification form (2026-12-15): "Guard + 4 invariants".** Vocabulary (`Record`)
  states the black-box predicate `valid_record_name(pocket_key, record_key)` once (grammar
  ruled 2026-12-10; false when either key has no UTF-8 encoding, ruled 2026-12-15), and
  Vocabulary (`Pocket`) defines `valid_pocket_key(pocket_key)` by reference as
  `valid_record_name(pocket_key, "x")` (ruled 2026-12-15) so the grammar is written once
  with no separate 1,022-byte rule. All five `Publish` rules require
  `valid_record_name(pocket_key, record_key)` second (`.2`, directly after
  `valid_rank(rank)` at `.1`, which T48 Stop 1 placed first on 2026-12-10). Four entity
  invariants are added (`PocketKeyValid` on `Pocket`, `RecordNameValid` on `Record`,
  `SupersededRecordNameValid` on `SupersededRecord`, and `DeadLetterRecordNameValid` on
  `DeadLetter`), raising the specification from 44 to 48 invariants.
- **Q2, `pocket_key` other than the lease's pocket on `ack` / `nack` (2026-12-15):
  "404 `record_not_held`".** Decision 0025's four lease refusals and their order
  (`LeaseNotActive` -> `LeaseNotYours` -> `RecordNotHeld` -> `MarkConflict`) stand with no
  fifth lease refusal. No record-name syntax precheck runs ahead of the lease checks, so a
  malformed decoded string for `pocket_key` or `record_key` answers `LeaseNotActive`, then
  `LeaseNotYours`, then `RecordNotHeld` (invalid JSON or a non-string field still fails
  JSON deserialization with 400 `bad_request`). `RecordNotHeld` (and `MarkConflict`) carry
  both submitted keys (quoted as two escaped values, never joined with `/`, so
  `("a/b", "c")` and `("a", "b/c")` never format alike), and `RecordNotHeld` is stated over
  the submitted `(pocket_key, record_key)` pair.
- **Q3, layers carrying `pocket_key` on `ack` / `nack` (2026-12-15): "Every layer".**
  `docs/specs/pachinko.allium` (`Consuming`'s `provides` and `AckMarksRecord`,
  `AckRepeats`, `NackMarksRecord`, `NackRepeats` taking `pocket_key` and requiring
  `pocket.key = pocket_key` at `.4`, keeping `Marked`'s fields unchanged),
  `crates/libpachinko` (`Queue::ack`, `Queue::nack`), `double/` (`Queue.ack`, `Queue.nack`,
  `Ack`, `Nack`), `crates/pachinko` (`SettleBody`, actor) and `loadgen/` all carry
  `pocket_key`. Because `quint/pachinko.qnt` does not model `Ack` or `Nack` yet, `QM06`
  inherits a note.
- **Q4, library validation API and `InvalidRecordName` fields (2026-12-15): "Checker that
  says which rule broke".** `PocketKey::new` and `RecordKey::new` remain infallible
  `String` wrappers so `ack` and `nack` preserve `LeaseActionRefusals` order. The library
  exports a zero-allocation validation function over borrowed strings returning a
  `#[non_exhaustive]` error enum naming the first broken rule in a documented order:
  `pocket_key` first (non-empty, then each `/`-separated segment left to right for
  non-empty, NUL/CR/LF and `.`/`..`), then `record_key` (non-empty, no `/`, NUL/CR/LF and
  not `.`/`..`), then the total UTF-8 byte length (`<= 1,024`). `Queue::publish` enforces
  it before `EqualRank` and before reading or advancing the clock, returning
  `PublishError::InvalidRecordName { pocket_key, record_key }` carrying only the two keys
  (matching `double/`'s `InvalidRecordName(pocket_key, record_key)` and T51 Q9's
  identifying-arguments rule, with no violation field on the refusal itself). In `double/`,
  a key that has no UTF-8 encoding (a lone surrogate) answers `InvalidRecordName` rather
  than `UnicodeEncodeError`.
- **Q5, wire details (2026-12-15): "Accept all".**
  - `PUT /records/{*name}` maps `InvalidRecordName` to 400 `bad_request`. The handler uses
    `axum`'s `Uri` extractor (not `OriginalUri`, whose feature is disabled in this
    workspace, and no bare `Path`) and reads `Uri::path()` after `BoundedJson<PublishBody>`,
    checking `--max-body-bytes` (413) -> content type, JSON, `#[serde(deny_unknown_fields)]`
    and `rank: i64` (`RankOutOfRange`, 400) -> raw URI path (`Uri::path()` split on literal
    `/` keeping empty segments, refusing `%2F`/`%2f`, strict two-hex-digit per-segment
    percent-decoding once to UTF-8, last-`/` split and `InvalidRecordName`, 400; query
    string excluded) -> base64 `payload` (400) -> `--max-payload-bytes` (413) -> queue
    (200 or 409 `equal_rank`).
  - `POST /records` checks `--max-body-bytes` (413) -> fail-fast JSON deserialization,
    `#[serde(deny_unknown_fields)]` and `RankOutOfRange` (400, 0-based `records[n]`) ->
    non-empty `records` (400) -> `--max-batch-rows` (413) -> `InvalidRecordName` across
    every row (400, 1-based `row N:`) -> base64 `payload` across every row (400, `row N:`)
    -> `--max-payload-bytes` across every row (413, `row N`) -> owner (200 with per-row
    `equal_rank`). Zero rows apply for any check that fails before the batch reaches the
    owner; once sent to the owner, a 408 `request_timeout` may still apply if the owner
    processes the queued command after the request times out.
  - Malformed percent escapes (`%`, `%2`, `%GG`) and non-UTF-8 decoded segments (`%FF`,
    overlong `%C0%AF`) answer 400 `bad_request` so `k%GG` never aliases `k%25GG`. A key
    whose decoded text literally contains `%2F` (`"x%2Fy"` on `POST /records`,
    `PUT /records/a/x%252Fy`) is valid.
  - `PUT /records/` is routed explicitly to answer a structured JSON 400 `bad_request`
    after the body checks (`--max-body-bytes`, content type, JSON/unknown fields and
    `RankOutOfRange` via `BoundedJson<PublishBody>`, not an empty `404 Not Found`);
    `PUT /records` answers 405 Method Not Allowed before any body check. A static subroute
    under `/records/` can shadow a valid record name on `PUT /records/{*name}` (when it
    has two or more segments or a catch-all), so no subroute matching a non-empty tail is
    placed under `/records/`.
  - The `http` crate drops a bare `#` fragment and anything after it before the service
    sees `Uri::path()`, so [HTTP API](../reference/http-api.md) instructs callers to
    percent-encode `#` as `%23`.
  - `pocket_key` is required on `POST /leases/{lease_id}/ack` and `/nack`, answering 400
    `bad_request` when missing. `SettleBody` declares its fields in order `consumer_id`,
    `pocket_key`, `record_key` (positional JSON arrays are undocumented wire forms and
    `T72` refuses them).
  - `BATCH_ENVELOPE_BYTES` moves from 88 to 90 (minimum default `--max-body-bytes` from
    `1,398,192` to `1,398,194`), fitting the shortest valid names (`"a"`, `"k"`) with the
    longest rank literal (`-9223372036854775808`).
- **Q6, `PublishError::EqualRank` (2026-12-15): "Add it in T60".** Rust's
  `PublishError::EqualRank` gains `pocket_key: PocketKey` alongside `key` and `rank`,
  matching `double/` and `quint/pachinko.qnt` so `Refusal::from_publish` no longer takes
  the pocket beside the error.
- **Q7, catalog scenarios and files (2026-12-15): "Both rows and all files".** Adds
  scenarios `S116` (`InvalidRecordName`, precedence, whole-batch precheck and raw-URI
  checks) and `S117` (`ack`/`nack` `pocket_key` matching, mismatch, missing and malformed
  keys), moving the catalog from 113 to 115 scenarios (21 `wire` scenarios), and updates
  `S020` to valid multi-segment Unicode keys without normalisation. Authorises every extra
  file named in Stop 1 Question 6 except `.github/workflows/ci.yml`, which is excluded:
  any re-shard of the CI workflow is a new Stop.
- **Q8, Quint model domain (2026-12-15): "Any validity rule".** Name pairs were ruled
  first and replaced after review T60-2 because the third pair's key (`"long"`) appeared in
  no valid name, so the model could not tell it from a bad key (`T60-2q` `B02`). Instead,
  `quint/pachinko.qnt` models `validNames: Set[(str, str)]` as a rigid state variable drawn
  by `init` from `tuples(pocketKeys, recordKeys).powerset()` and filtered by
  `drawn.contains((n._1, "x"))`, and kept unchanged by every `step`. That filter enforces
  the one assumption `PocketKeyValid` needs — `(p, k)` valid implies `(p, "x")` valid
  (stated at `valid_pocket_key` in `docs/specs/pachinko.allium` and property-tested over
  generated long and multi-byte keys in `crates/libpachinko` and `double/`) — and reaches
  all 125 lawful relations over `pachinko_walk`'s `pocketKeys = Set("a", "a/b", "x")` and
  `recordKeys = Set("x", "a", "k")` (`"a"` and `"x"` appear in both domains so swapped
  arguments show). `valid_record_name(p, k)` reads `validNames.contains((p, k))` and
  `valid_pocket_key(p)` is defined by reference as `valid_record_name(p, "x")`; all four
  modelled publish guards require `valid_record_name(pocket_key, record_key)` after
  `valid_rank(rank)`; `Answer`, `UnansweredStepChangesNothing` and `publishRefusal` add
  `InvalidRecordName({ pocket_key, record_key })` between `RankOutOfRange` and `EqualRank`.
  Four properties are appended (`PublishRefusals_InvalidRecordName`, `PocketKeyValid`,
  `RecordNameValid`, `SupersededRecordNameValid`, all reading `validNames` directly rather
  than calling `valid_record_name` or `valid_pocket_key`, with `RankOutOfRange` checked
  before `InvalidRecordName` proved by the model and no claim of proving
  `InvalidRecordName` before `EqualRank`, since no reachable state has both).
  `DeadLetterRecordNameValid` and `pocket_key` on `Ack`/`Nack` are deferred under "Not yet
  modelled" for `QM06`, and `QM10`/`QM12` compare `InvalidRecordName` when built
  ([decision 0022](0022-quint-model-of-the-queue.md)).
- **Q9, Quint mutants (2026-12-15): "Nine".** Adds nine `t60` mutants (the three from Q8 —
  `PublishIntoNewPocket` skipping the check, `InvalidRecordName` answering `NoAnswer`, and
  name checked before rank — plus `PublishNewKey` skipping the check, keys judged
  separately, keys swapped, a valid name refused, the `(p, "x")` assumption dropped from
  `init`, and a superseded entry storing a bad name) alongside eight re-cut existing
  patches, bringing the model to 51 properties, 11 witnesses and 42 mutants in 4 shards of
  11, 11, 10 and 10 (76 runs and 1 receipt whole; 97 runs and 27 receipts in the CI join).
  `quint/verify.txt` and `.github/workflows/ci.yml` stay unchanged.

## Consequences

- **Wire break.** Clients sending `PUT /pockets/{pocket_key}/records/{record_key}` receive
  `404 Not Found`, and `POST /leases/{lease_id}/ack` or `/nack` bodies omitting
  `pocket_key` receive 400 `bad_request`. The service has no users yet, and `loadgen/`
  moves in the same ticket (percent-encoding each pocket segment and the record key
  individually).
- **Library API break.** `Queue::ack` and `Queue::nack` take `&PocketKey`;
  `PublishError` gains `InvalidRecordName { pocket_key, record_key }` and
  `PublishError::EqualRank` gains `pocket_key`; `LeaseActionError::RecordNotHeld` and
  `MarkConflict` carry both `pocket_key` and `record_key`.
- **Subtree reservation and `405` on `/records/`.** Because `axum` matches paths before
  HTTP methods, a static subroute under `/records/` can shadow a valid record name on
  `PUT /records/{*name}` (when it has two or more segments or a catch-all, and even a
  single-segment static route turns `PUT` on that segment into `405` instead of `400`).
  Routing `/records/` for `PUT` causes `GET` and `POST /records/` to answer `405 Method
  Not Allowed` instead of `404 Not Found`.
- **Client and proxy URI behaviour.** HTTP clients and proxies may collapse `/./` or
  `/../` or strip `#` fragments before requests reach the service. Callers must validate
  keys and percent-encode `#` as `%23` before constructing URLs; raw `TcpStream` tests pin
  the server's own checks.
- **No separate error code for wrong `pocket_key` on `ack` / `nack`.** Answering 404
  `record_not_held` keeps decision 0025's four lease refusals and stays compatible with
  future multi-pocket leases, at the cost of not distinguishing a wrong `pocket_key` from
  an unheld `record_key` in the lease's pocket by status or error code (the message quotes
  both submitted keys).
- **No reachable overlap between `InvalidRecordName` and `EqualRank`.** Because every
  stored record has a valid name, no reachable state violates both on a single publish;
  the refusal order is observable on `POST /records` across a batch holding both an
  `equal_rank` row and an invalid-name row.
- **Two-byte startup floor increase.** `--max-body-bytes` requires at least 2 bytes more
  than before (`1,398,194` at default `--max-payload-bytes`).
- **Scenario S020 and obligation tag shifts.** S020 moves away from NUL bytes and slashes
  inside `record_key` to valid multi-segment Unicode keys; inserting guards at `.2` in the
  five `Publish` rules and `.4` in the four `Ack`/`Nack` rules shifts existing
  `rule-failure` obligation tags after them.
- **Checker limits on black-box predicates.** As T60's Allium 3.6.1 trial showed, the
  pinned checker verifies syntax but does not typecheck field accesses, arities or
  identifiers inside black-box function calls; correctness of `valid_record_name` and
  `valid_pocket_key` calls rests on human and review inspection and on the double and
  library suites.

## What would reopen this

- Multi-pocket leases or prefix-scoped pulls, which would test whether flat `pocket_key`
  storage and `RecordNotHeld` remain sufficient.
- Future item routes under `/records/{*name}` (such as `GET` or `DELETE`) needing sibling
  subroutes under `/records/`.
- A caller need to distinguish a mismatched `pocket_key` from an unheld `record_key` on
  `ack`/`nack` by error code rather than message text.
- A requirement to raise or lower the 1,024-byte UTF-8 full-name cap.
- A future version of Allium adding native UTF-8 byte-length and string-splitting
  operators so `valid_record_name` can be expressed without a black-box function.

## Related pages

- [`pachinko.allium`](../specs/pachinko.allium), the root module
- [Prior art](../explanation/prior-art.md)
- [HTTP API](../reference/http-api.md)
- [Testing](../reference/testing.md)
- [Decision 0022: A Quint model of the queue](0022-quint-model-of-the-queue.md)
- [Decision 0023: Where the pocket order lives](0023-pocket-order.md)
- [Decision 0025: The caller contract](0025-caller-contract.md)
- [Decision 0027: No joining: a consumer is the id it sends](0027-no-joining.md)
