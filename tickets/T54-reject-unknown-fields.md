---
id: T54
title: "Reject a field no route reads: every JSON request body answers 400 bad_request naming the unknown field and, in a batch, its row"
status: done
depends_on: [T45]
parallel_with: []
branch: ticket/t54-reject-unknown-fields
estimated_size: S
---

# T54: Reject a field no route reads: every JSON request body answers 400 `bad_request` naming the unknown field and, in a batch, its row

## Context

Every JSON body the service takes ignores a field its route does not read. A client that
misspells an optional field, or still sends one that was removed, is answered as if the
field had done something.

T45 removed `publisher_id` from both publish bodies and asked the maintainer what a body
that still sends it should get. The answer of 2026-12-08: "The service is not currently in
use, so we should do whatever is considered best practice, and what will result in the best
user experience." Codex Sol, asked for a read on practice, advised rejecting unknown fields
on every request body, in a ticket of its own. Asked about that, the maintainer answered
"Draft a ticket (Recommended)". This is that ticket. T45 itself left unknown fields ignored
(`docs/decisions/0027-no-joining.md`).

### What exists today

Read at T45's branch; step 1 reads them again on the base.

- Six types are deserialized from a request, each with serde's default, which ignores
  unknown fields: `PublishBody` and `PullBody` in `crates/pachinko/src/http.rs`,
  `BatchBody` and its row `BatchRow` in `crates/pachinko/src/http/batch.rs`, and
  `SettleBody` and `LeaseBody` in `crates/pachinko/src/http/leases.rs`.
- `BoundedJson` reads every body and `Refusal::from_json` turns a body that does not
  deserialize into 400 `bad_request` with axum's text.
- Two wire tests pin that the field is ignored, and both turn over:
  `a_publish_that_still_sends_publisher_id_is_accepted_and_the_field_ignored` in
  `crates/pachinko/tests/http.rs` and
  `a_batch_that_still_sends_publisher_id_is_accepted_and_the_field_ignored` in
  `crates/pachinko/tests/batch_publish.rs`.
- T45 tried `#[serde(deny_unknown_fields)]` on the batch body and then on its row, as a
  scratch edit to see a test fail. Each answered 400 `bad_request`, with these messages:

  ```text
  Failed to deserialize the JSON body into the target type: publisher_id: unknown field `publisher_id`, expected `records` at line 1 column 15
  Failed to deserialize the JSON body into the target type: records[0].publisher_id: unknown field `publisher_id`, expected one of `pocket_key`, `record_key`, `rank`, `payload` at line 1 column 88
  ```

  The second names the row as `records[0]`. The route's other refusals count rows from 1
  ("row 2: payload is not base64"). See Open points.

### Risks (`CONVENTIONS.md` §13)

- **A body type added later** has serde's default again. Nothing but a test per route, or
  review, holds the rule.
- **The message echoes the field's name**, which the client chose. The body cap bounds it.
- **T50 to T52 change the same bodies.** T52 lands the named refusals and what a lease
  action carries. Whichever lands second re-reads the first.

## Goal

A JSON request body with a field its route does not read is refused with 400
`bad_request`, the message names the field and, in a batch, the row, and nothing is
applied.

## Non-goals

- Any change to the specification, the Quint model, the library or the double: the wire's
  shape is the service's.
- Query strings, headers and reply bodies.
- A new error code.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `crates/pachinko/src/http.rs`, `http/batch.rs`, `http/leases.rs` | shared, own lines | The six types; the doc comment on `PublishBody`; the row's number, if step 1 says so |
| `crates/pachinko/tests/http.rs`, `tests/batch_publish.rs` | shared, own lines | The two tests that turn over; one refusal per body |
| `docs/reference/http-api.md` | shared, own lines | The paragraph that says an unread field is ignored; the batch's check table |
| `docs/decisions/0027-no-joining.md` | shared, own lines | A dated pointer where it says unknown fields are ignored |
| `CHANGELOG.md` | shared, own lines | One BREAKING entry under `pachinko`'s Unreleased section |
| `tickets/README.md` | shared, own lines | T54's Status cell |
| `tickets/T54-reject-unknown-fields.md` | ticket | `status:` and hand-back notes |

## Steps

1. Read `AGENTS.md`, this ticket and `tickets/CONVENTIONS.md` §11, §13 and §14. Use the
   `rust-change` skill. `just initialize` (network, authorised). Run `just check` on the
   untouched worktree and quote its last line. List every type the service deserializes
   from a request on the base. **Stop:** put the open point on the row's number to the
   maintainer.
2. Write the tests first and quote each one red: for each route that takes a body, a
   request whose body has one unknown field answers 400 `bad_request`, the message names
   the field, and nothing changed. For a batch, the field on the body and on the second
   of two rows, with the first row not applied.
3. Make the change, then the pages and the changelog.
4. **Adversarial review T54-1**, over the whole diff (`CONVENTIONS.md` §14).
5. Run the Verification block, write the hand-back notes, commit. Ask before pushing, and
   ask again before opening the pull request.

## Acceptance criteria

- Every type deserialized from a request refuses an unknown field, and each route that
  takes a body has a wire test that shows it, red before the change.
- The message names the field, and in a batch the row in the form step 1 settled.
- A refused batch applies no row.
- A body with only the fields its route reads is answered as before: no other wire test
  has a changed assertion.
- No page says an unknown field is ignored, outside `docs/decisions/` and `CHANGELOG.md`.
- The load generator sends no field a route does not read.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). The
last search is run at step 1 too, before any edit, and must match then.

```bash
set -o pipefail
# every request type, to compare with the next count
rg -n -A 3 'derive\(.*Deserialize' crates/pachinko/src/http.rs crates/pachinko/src/http; echo "exit $?"
rg -c 'deny_unknown_fields' crates/pachinko/src/http.rs crates/pachinko/src/http; echo "exit $?"
# the old promise is gone: rg must exit 1, so this prints "exit 0"
rg -n -U 'does not (read|declare)[^.]*is\s+(///\s+)?ignored|required, is ignored' docs/reference crates/pachinko/src
[ "$?" -eq 1 ]; echo "exit $?"
just test; echo "exit $?"
just test-loadgen; echo "exit $?"
just coverage; echo "exit $?"
just check; echo "exit $?"
git status --short; echo "exit $?"
```

## Open points

- Settled at step 1: how a batch's message names the row. The maintainer ruled serde's
  0-based path (`records[1].publisher_id`), the form a missing or wrongly typed row field
  already had; the route's own checks keep "row 2: ...". The hand-back notes quote the
  answer.
- Left open: the refusal echoes the unknown field's name twice (in serde's path and in
  its message), so a reply to a body made of one long field name approaches twice
  `--max-body-bytes`. The ticket's Risks accept the echo; bounding it would change every
  `bad_request` message and is a change of its own (review T54-1, breakage-4).

## Hand-back notes

### Baseline

At `1fe682d`, the untouched worktree, after `just initialize` (run with `~/.cargo/bin` first
on `PATH`, because pixi's `cargo` otherwise shadows rustup's and `check-toolchain` stops):

```text
$ just check; echo "exit $?"
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
exit 0
```

The step-1 searches at `1fe682d`, before any edit; the last one matches, as the
Verification block requires:

```text
$ rg -n -A 3 derive(.*Deserialize ...
crates/pachinko/src/http.rs:360:#[derive(Debug, Deserialize)]
crates/pachinko/src/http.rs-361-struct PublishBody {
crates/pachinko/src/http.rs-362-    rank: i64,
crates/pachinko/src/http.rs-363-    /// The payload bytes, base64 with the standard alphabet and padding.
--
crates/pachinko/src/http.rs:368:#[derive(Debug, Deserialize)]
crates/pachinko/src/http.rs-369-struct PullBody {
crates/pachinko/src/http.rs-370-    limit: i64,
crates/pachinko/src/http.rs-371-}
--
crates/pachinko/src/http/leases.rs:14:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/leases.rs-15-pub(super) struct SettleBody {
crates/pachinko/src/http/leases.rs-16-    consumer_id: String,
crates/pachinko/src/http/leases.rs-17-    record_key: String,
--
crates/pachinko/src/http/leases.rs:21:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/leases.rs-22-pub(super) struct LeaseBody {
crates/pachinko/src/http/leases.rs-23-    consumer_id: String,
crates/pachinko/src/http/leases.rs-24-}
--
crates/pachinko/src/http/batch.rs:14:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/batch.rs-15-pub(super) struct BatchBody {
crates/pachinko/src/http/batch.rs-16-    records: Vec<BatchRow>,
crates/pachinko/src/http/batch.rs-17-}
--
crates/pachinko/src/http/batch.rs:20:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/batch.rs-21-struct BatchRow {
crates/pachinko/src/http/batch.rs-22-    pocket_key: String,
crates/pachinko/src/http/batch.rs-23-    record_key: String,
exit 0
$ rg -c deny_unknown_fields ...
exit 1
$ rg -n -U old promise
crates/pachinko/src/http.rs:358:/// publisher; a field it does not declare, such as the `publisher_id` it once
crates/pachinko/src/http.rs:359:/// required, is ignored.
docs/reference/http-api.md:51:A field a JSON body carries that its route does not read is ignored, on every route. A
exit 0
```

The routes that take a JSON body are seven over six types: `PUT
/pockets/{pocket_key}/records/{record_key}` (`PublishBody`), `POST /records` (`BatchBody`
and its row `BatchRow`), `POST /consumers/{consumer_id}/pull` (`PullBody`), `POST
/leases/{lease_id}/ack` and `.../nack` (`SettleBody`), `.../renew` and `.../release`
(`LeaseBody`). No other route reads a body.

### The maintainer's answer (step 1)

Asked on 2026-12-09 through the question dialog, with the same two-row request drawn under
each option. Before the question, the builder (Gemini 4 Neon) and Codex Sol
(`gpt-6.2-sol`) each recommended serde's path; Sol's objection was that one row is
`records[1]` in one message and `row 2` in another. The options were A, serde's 0-based
path from `#[serde(deny_unknown_fields)]`; B, rewriting axum's `records[<n>]` prefix into
`row <n+1>:`; C, a route check over extra keys collected with `#[serde(flatten)]`. The
answer: "A: records[1] (Recommended)". A batch row's unknown field is therefore named
`records[1].publisher_id`, the form a missing or wrongly typed row field already had,
and the route's own checks keep "row 2: ...".

A second ruling came from the review (below, conformance-3): "Drop T45's sentence
(Recommended)", so `CHANGELOG.md` no longer says, in the same Unreleased section, that a
stale `publisher_id` is accepted and ignored.

### Red tests

Ran at `d79281b` (`cargo test --package pachinko --test http --locked -- --test-threads=1`,
exit 101: 23 passed, 6 failed; and
`cargo test --package pachinko --test batch_publish --locked -- --test-threads=1`, exit 101:
13 passed, 2 failed). Every new wire test failed red; every existing wire test passed.

`crates/pachinko/tests/http.rs`:

```text
a_publish_with_an_unknown_field_is_bad_request_and_lands_nothing
  assertion `left == right` failed: (200, Object {"outcome": String("created")})
    left: (200, Null)
   right: (400, String("bad_request"))

a_pull_with_an_unknown_field_is_bad_request_and_claims_nothing
  assertion `left == right` failed: (200, Object {"expires_at": Number(1796869856113), "lease_id": String("10c16d2d5705526e0000000000000001"), "outcome": String("batch"), "pocket_key": String("pk"), "records": Array [Object {"payload": String("dg=="), "rank": Number(1), "record_key": String("k")}]})
    left: (200, Null)
   right: (400, String("bad_request"))

an_ack_with_an_unknown_field_is_bad_request_and_changes_nothing
  assertion `left == right` failed: (200, Object {"outcome": String("acked")})
    left: (200, Null)
   right: (400, String("bad_request"))

a_nack_with_an_unknown_field_is_bad_request_and_changes_nothing
  assertion `left == right` failed: (200, Object {"outcome": String("nacked")})
    left: (200, Null)
   right: (400, String("bad_request"))

a_renew_with_an_unknown_field_is_bad_request_and_changes_nothing
  assertion `left == right` failed: (200, Object {"expires_at": Number(1796869856143)})
    left: (200, Null)
   right: (400, String("bad_request"))

a_release_with_an_unknown_field_is_bad_request_and_changes_nothing
  assertion `left == right` failed: (200, Object {"pocket": String("queued")})
    left: (200, Null)
   right: (400, String("bad_request"))
```

`crates/pachinko/tests/batch_publish.rs`:

```text
a_batch_body_with_an_unknown_field_is_bad_request_and_applies_no_row
  assertion `left == right` failed: (200, Object {"outcomes": Array [String("created")]})
    left: (200, Null)
   right: (400, String("bad_request"))

a_batch_row_with_an_unknown_field_is_bad_request_naming_the_row_and_applies_no_row
  assertion `left == right` failed: (200, Object {"outcomes": Array [String("created"), String("created")]})
    left: (200, Null)
   right: (400, String("bad_request"))
```

The manager reran both binaries at `878252b` (the red tests and their notes, before any
change to `src/`): `http` 23 passed, 6 failed; `batch_publish` 13 passed, 2 failed; the
failures were the eight tests above, each answering 200.

### Verification output

At `d62436a` (`sh ai_tmp/verify.sh`, the ticket's block with each recipe's output
trimmed to its tail, `~/.cargo/bin` first on `PATH`):

```text
$ rg -n -A 3 derive(.*Deserialize ...
crates/pachinko/src/http.rs:360:#[derive(Debug, Deserialize)]
crates/pachinko/src/http.rs-361-#[serde(deny_unknown_fields)]
crates/pachinko/src/http.rs-362-struct PublishBody {
crates/pachinko/src/http.rs-363-    rank: i64,
--
crates/pachinko/src/http.rs:369:#[derive(Debug, Deserialize)]
crates/pachinko/src/http.rs-370-#[serde(deny_unknown_fields)]
crates/pachinko/src/http.rs-371-struct PullBody {
crates/pachinko/src/http.rs-372-    limit: i64,
--
crates/pachinko/src/http/leases.rs:14:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/leases.rs-15-#[serde(deny_unknown_fields)]
crates/pachinko/src/http/leases.rs-16-pub(super) struct SettleBody {
crates/pachinko/src/http/leases.rs-17-    consumer_id: String,
--
crates/pachinko/src/http/leases.rs:22:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/leases.rs-23-#[serde(deny_unknown_fields)]
crates/pachinko/src/http/leases.rs-24-pub(super) struct LeaseBody {
crates/pachinko/src/http/leases.rs-25-    consumer_id: String,
--
crates/pachinko/src/http/batch.rs:14:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/batch.rs-15-#[serde(deny_unknown_fields)]
crates/pachinko/src/http/batch.rs-16-pub(super) struct BatchBody {
crates/pachinko/src/http/batch.rs-17-    records: Vec<BatchRow>,
--
crates/pachinko/src/http/batch.rs:21:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/batch.rs-22-#[serde(deny_unknown_fields)]
crates/pachinko/src/http/batch.rs-23-struct BatchRow {
crates/pachinko/src/http/batch.rs-24-    pocket_key: String,
exit 0
$ rg -c deny_unknown_fields ...
crates/pachinko/src/http.rs:2
crates/pachinko/src/http/leases.rs:2
crates/pachinko/src/http/batch.rs:2
exit 0
$ old promise
exit 0
$ just test

test result: ok. 26 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s

all doctests ran in 0.55s; merged doctests compilation took 0.32s
exit 0
$ just test-loadgen

test result: ok. 14 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s

exit 0
$ just coverage
mkdir -p target/llvm-cov
cargo llvm-cov report --lcov --output-path target/llvm-cov/lcov.info

    Finished report saved to target/llvm-cov/lcov.info
exit 0
$ just check

All checks passed and the worktree is unchanged.
exit 0
$ git status --short
exit 0
```

`just check` and its `git status --short` are run again after this hand-back commit; the
pull request quotes that run.

### Adversarial review

T54-1, over the whole diff as it stood at `0dedec9` (`1fe682d...0dedec9`, the change, its tests and pages). Reviewer: Codex with `gpt-6.2-sol` (Sol)
in place of §14's `gpt-6-astra`, as the maintainer asked for this ticket, `codex exec -s
read-only`, two lenses in parallel (conformance, breakage). Triage: a fresh-context Claude
Opus 5.5 subagent that neither wrote nor reviewed the change; it checked each finding by
reading the code and by probing the built binary. No high-severity finding was valid, so §14 asks for no second round, and the fixes (`5ef5f16`) and the hand-back edits (`d62436a`) were not re-reviewed by Sol.

| Finding | Severity | Verdict | Reason | Outcome |
| --- | --- | --- | --- | --- |
| conformance-1 | medium | invalid | The README Status cell said `done` before `status:`; both now say `done` in this hand-back commit, as T45 and T49 did | `status: done` set here |
| conformance-2 | low | valid | Deserialization reports only its first error, so "naming any unknown field" overpromised | `http-api.md` batch table reworded (`5ef5f16`) |
| conformance-3 | low | valid, ruled | T45's Unreleased line still said a stale `publisher_id` is accepted and ignored; editing another ticket's line went to the maintainer | Sentence dropped (`d62436a`) |
| conformance-4 | low | Context invalid; Open points valid | A done ticket's Context describes the state before it; the open point needed settling | Open points rewritten (`d62436a`) |
| conformance-5 | low | invalid | The builder's sandbox had no `just`; red evidence only shows each test failing, and the manager's `just` runs cover the rest | None |
| breakage-1 | medium | invalid | The removed test is one of the two the ticket turns over; the probe shows a clean two-row identical batch still answers `["created","equal_rank"]` | None |
| breakage-2 | low | invalid | The extractor refuses the body before the handler runs, so no renewal can precede the 400; the 5 ms step is the file's pattern | None |
| breakage-3 | low | valid | A bare `contains` would pass a wrong path prefix | Row test pins `the target type: records[1].publisher_id: ...` (`5ef5f16`) |
| breakage-4 | low | handed back | The field name is echoed twice, so a reply can approach twice the body cap; a fix changes every `bad_request` message | Open points |
| breakage-5 | low | invalid | No route takes a schemaless body; a later body type is the Risks' first point already | None |

The re-run after the fixes is the Verification output above, at `d62436a`. The raw
findings and verdicts stay in `ai_tmp/review/T54-1/`.

A closing `/code-review` (Claude Opus 5.5, medium, read-only, over `1fe682d...6aec59d`)
found one nit, the doubled echo of breakage-4, which Open points already holds. A wider
search than the Verification block's, `rg -n -i 'unknown field|is ignored|field
ignored|fields? (are|is) ignored' docs README.md crates loadgen double -g
'!docs/decisions/**' -g '!CHANGELOG.md'` at `6aec59d`, found no page that says an
unknown field is ignored: its two "is ignored" lines are about `RUST_LOG` and the gate's
recipe order.

### Who did what

A remote Gemini 4 Neon agent (`agy --remote-agent`) wrote the tests, the change, the
pages and the review fixes (`d79281b`, `878252b`, `0dedec9`, `5ef5f16`). Claude Opus 5.5,
as manager, ran the baseline and every local gate, put the rulings to the maintainer, ran
the review and its triage, and wrote this hand-back (`d62436a` and the commit after it).
`origin/quint-spec` was fetched before the review and again before this hand-back; it was
still `1fe682d`, so nothing was merged.
