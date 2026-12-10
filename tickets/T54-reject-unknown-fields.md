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

```sh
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

### The maintainer's answer (step 1)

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

### Verification output

### Adversarial review
