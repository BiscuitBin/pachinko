---
id: T72
title: "Take a JSON object and nothing else: every request body, and every row of a batch, refuses a positional array with 400 bad_request"
status: done
depends_on: []
parallel_with: []
branch: ticket/t72-object-only-bodies
estimated_size: S
---

# T72: Take a JSON object and nothing else: every request body, and every row of a batch, refuses a positional array with 400 `bad_request`

## Context

`docs/reference/http-api.md` documents every request body as a JSON object. The service
also takes a JSON array, and reads its items as the fields in the order the Rust struct
declares them. serde's derived `Deserialize` accepts both forms, and
`#[serde(deny_unknown_fields)]`, which `T54` added, does not change that.

So a body nobody documented is accepted, and its meaning depends on the order of fields in
a private struct. Reordering two fields of the same type, such as `pocket_key` and
`record_key`, would silently change what such a request does.

A reviewer found this while `T69` was closing. On 2026-12-15 the maintainer, asked whether
they wanted a small ticket to make every request body object-only, answered "Draft a
ticket for me (Recommended)".

### What exists today

Measured on 2026-12-15 against `target/debug/pachinko`, in this order, on one service that
started empty. `{lease_id}` is the id the pull answered with. Step 1 measures it again on
the base.

| Request | Answer |
| --- | --- |
| `PUT /pockets/p/records/k1` with `[1,"YQ=="]` | 200 `{"outcome":"created"}` |
| `POST /records` with `{"records":[["p","k4",1,"YQ=="]]}` | 200 `{"outcomes":["new_key"]}` |
| `POST /records` with `[[["p","k5",1,"YQ=="]]]` | 200 `{"outcomes":["new_key"]}` |
| `POST /consumers/c/pull` with `[10]` | 200 and a batch |
| `POST /leases/{lease_id}/ack` with `["c","k1"]` | 200 and the new `expires_at` |
| `POST /leases/{lease_id}/nack` with `["c","k4"]` | 200 and the new `expires_at` |
| `POST /leases/{lease_id}/renew` with `["c"]` | 200 and the new `expires_at` |
| `POST /leases/{lease_id}/release` with `["c"]` | 200 and the pocket's fate |

An array with too many items is already refused: `[1,"YQ==",9]` answers 400.

- Six types are deserialized from a request: `PublishBody` and `PullBody` in
  `crates/pachinko/src/http.rs`, `BatchBody` and its row `BatchRow` in
  `crates/pachinko/src/http/batch.rs`, and `SettleBody` and `LeaseBody` in
  `crates/pachinko/src/http/leases.rs`.
- Every body passes through one extractor, `BoundedJson` in `crates/pachinko/src/http.rs`,
  which calls `Json::<T>::from_request`. Only `BatchRow` is nested inside another type.

### A form that works

A generic wrapper whose `Deserialize` calls `deserialize_map`, with a visitor that
implements `visit_map` alone and hands the map to the inner type through
`serde::de::value::MapAccessDeserializer`. Used once in `BoundedJson` it covers all seven
routes, and used as the element type of `BatchBody`'s `records` it covers the rows.

It was tried on 2026-12-15 in a scratch crate, with the versions `Cargo.lock` pins (`serde`
1.0.230, `serde_json` 1.0.157, `serde_path_to_error` 0.1.20). Objects were accepted as
before, the messages for an unknown, duplicate or wrongly typed field kept their path, and
arrays were refused with these messages:

```text
records[1]: invalid type: sequence, expected a JSON object at line 1 column 74
invalid type: sequence, expected a JSON object at line 1 column 0
```

The first is an array row, the second an array body. This is a suggestion: any form that
meets the acceptance criteria will do, and it needs no new dependency.

### Risks (`CONVENTIONS.md` §13)

- **A body type added later.** Wrapping inside `BoundedJson` covers any new body, but a new
  type nested in a body, as `BatchRow` is, needs the wrapper of its own. A test per nested
  type holds the rule.
- **A changed message.** A body that is neither an object nor an array, such as `null` or
  `7`, is refused today with a message that names the private struct. The wrapper changes
  that text. The status and the code stay.
- **Other tickets touch the same files.** `T60` replaces the publish route, and `T70`, a
  draft on hold until `T71` is done, would add a field to `PublishBody` and `BatchRow`.
  Whichever lands second re-reads the first. `T70`'s Stop 1 asks the maintainer how its two
  publish bodies refuse an array; if this ticket lands first, that question is answered.

## Goal

A request body, or a row of a batch, that is not a JSON object is refused with 400
`bad_request`, a batch's message names the row, and nothing is applied. Every documented
request is answered as before.

## Non-goals

- Any change to the specification, the Quint model, the library or the double: the wire's
  shape is the service's.
- Reply bodies, query strings and headers.
- A new error code, or a change to the order of the existing refusals.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `crates/pachinko/src/http.rs`, `crates/pachinko/src/http/batch.rs` | shared, own lines | The object-only form, in `BoundedJson` and on the batch's row |
| `crates/pachinko/tests/http.rs`, `crates/pachinko/tests/batch_publish.rs` | shared, own lines | One refusal per route that takes a body, and the array row |
| `docs/reference/http-api.md` | shared, own lines | The paragraph on request bodies, the batch's check table and the `bad_request` row |
| `CHANGELOG.md` | shared, own lines | One BREAKING entry under `pachinko`'s Unreleased section |
| `tickets/README.md` | shared, own lines | T72's Status cell |
| `tickets/T72-object-only-bodies.md` | ticket | `status:` and hand-back notes |

## Steps

1. Read `AGENTS.md`, this ticket and `tickets/CONVENTIONS.md` §11, §13 and §14. Use the
   `rust-change` skill. Run `just initialize` (network, authorised by this step), then
   `just check` on the untouched worktree, and quote its last line. List every type the
   service deserializes from a request on the base, and every route that takes a body.
   Send each route the array form of its body, and quote the answers. If the base differs
   from "What exists today" in more than a route's path or an added field, stop and ask.
2. Write the tests first and quote each one red. For each route that takes a body, the
   array form of a valid body answers 400 `bad_request` and nothing changed: no record
   stored, no pocket claimed, no mark set, no lease renewed or ended. For a batch, send an
   array body, and an array as the second of two rows; the message names `records[1]` and
   the first row is not applied.
3. Make the change, then the page and the changelog.
4. **Adversarial review T72-1**, over the whole diff (`CONVENTIONS.md` §14).
5. Commit the change, then run the Verification block at that commit: it compares commits
   and needs a clean worktree. Write the hand-back notes with its output headed by the
   commit, set `status: done` here and in `tickets/README.md`, commit, and run
   `just check` once more. **Authorisation required:** pushing the branch and
   opening the pull request are each asked for separately.

## Acceptance criteria

- Each route that takes a body has a wire test that sends the array form and gets 400
  `bad_request` with nothing applied, red before the change.
- An array row is refused, its message names the row as `records[n]` counted from 0, and no
  row of that batch is applied.
- A body over `--max-body-bytes` is still 413 `body_too_large`, whatever its shape.
- Every documented request is answered as before: no other wire test has a changed
  assertion, and an unknown field is still refused by name with its path.
- `docs/reference/http-api.md` says a request body, and a batch's row, is a JSON object and
  that any other JSON value is refused.
- No dependency is added, and `Cargo.lock` is unchanged.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed"). Set
`base` to the remote-tracking branch the worktree was cut from. The wire tests are the
evidence for the behaviour; the first command lists the types to hold them against.

```bash
set -o pipefail
base=origin/quint-spec
grep -rn -A 2 'derive(.*Deserialize' crates/pachinko/src/http.rs crates/pachinko/src/http; echo "exit $?"
# positive control: the diff is read and names the extractor's file (exit 0)
git diff --name-only "${base}...HEAD" | grep -c -F 'crates/pachinko/src/http.rs'; echo "exit $?"
# no dependency moved: git diff --quiet exits 0 only when there is no difference
git diff --quiet "${base}...HEAD" -- Cargo.lock Cargo.toml crates/pachinko/Cargo.toml; echo "exit $?"
just test; echo "exit $?"
just test-loadgen; echo "exit $?"
just check; echo "exit $?"
status_out=$(git status --short) && [ -z "$status_out" ]; echo "exit $?"
```

## Open points

None blocks this ticket. The review found four gaps that were on the base before it, and a
separate triage handed each back. No ticket is written for them.

- **No test tells the `Content-Length` check from the read limit.** With the check in
  `BoundedJson` deleted, every `pachinko` test still passes. A wire test would declare
  `--max-body-bytes` + 1 with `expect: 100-continue`, withhold the body, and expect 413
  rather than `100 Continue`.
- **The wire tests' 30-second watchdog counts the client's time.** `serve_while` in
  `crates/pachinko/tests/batch_publish.rs` and `serve_with_while` in
  `crates/pachinko/tests/http.rs` bound the whole run, so a client stalled for 30 seconds
  fails with `serve did not stop in time`. The bound should start when the stop is sent.
- **The routes table omits a 413.** The rows of `docs/reference/http-api.md` for pull, ack,
  renew and release do not name `body_too_large`. The page states the limit for every route
  further down.
- **An older changelog entry is loosely worded.** The Unreleased entry for the move to
  `POST /records` says its body is unchanged. That is true of the move alone: the
  unknown-field entry and this ticket's each change what a body may be.

## Hand-back notes

Built by a remote Gemini agent (`gemini-4-neon-high`) and gated, measured and reviewed by a
managing Claude Code agent (`claude-opus-5-5`). The change is `fa074e6`, the review's fixes
are `06e5083`. The base is `origin/quint-spec` at `1d04555`; it had not moved when fetched
after the last gate. `docs/specs/`, `quint/`, `crates/libpachinko/` and `double/` are
untouched, so `just verify-quint` was not run. No decision record and no ticket number was
taken.

### What was built

- `JsonObject<T>` in `crates/pachinko/src/http.rs`: the map-only wrapper "A form that works"
  describes. `BoundedJson` applies it to every body, and `BatchBody`'s `records` holds
  `JsonObject<BatchRow>`.
- Ten wire tests, all in `crates/pachinko/tests/batch_publish.rs`. `tests/http.rs` holds
  996 code lines, and `rustqual.toml` refuses a test file over 1,000, so it is unchanged.

### What later tickets must keep

- A body read through `BoundedJson` is object-only already. A struct **nested** in a body
  needs `JsonObject` of its own and a test of its own, as `BatchRow` has.
- A newtype around a body needs `#[serde(transparent)]`; a derived newtype refuses a map.
- `T60` replaces the publish route: its new route keeps `BoundedJson`, and the array test
  for the publish moves to the new path.
- `T70`'s question on how the two publish bodies refuse an array is answered: every
  positional array, of any length, is refused on every route.

### Baseline (step 1)

At `1d04555`, the untouched worktree, after `just initialize` (with `~/.cargo/bin` first on
`PATH`):

```text
$ just check; echo "exit $?"
All checks passed and the worktree is unchanged.
exit 0
```

The base has the six types and seven body routes "What exists today" lists, and answered as
its table says. At `1d04555`, on one service that started empty:

```text
PUT /pockets/p/records/k1 [1,"YQ=="]
  -> {"outcome":"created"} [200]
POST /records {"records":[["p","k4",1,"YQ=="]]}
  -> {"outcomes":["new_key"]} [200]
POST /records [[["p","k5",1,"YQ=="]]]
  -> {"outcomes":["new_key"]} [200]
POST /consumers/c/pull [10]
  -> {"outcome":"batch","lease_id":"01a27c5c-5e5e-766b-ae37-adf5f2a19800","pocket_key":"p","expires_at":1797383057982,"records":[{"record_key":"k1","rank":1,"payload":"YQ=="},{"record_key":"k4","rank":1,"payload":"YQ=="},{"record_key":"k5","rank":1,"payload":"YQ=="}]} [200]
POST /leases/01a27c5c-5e5e-766b-ae37-adf5f2a19800/ack ["c","k1"]
  -> {"expires_at":1797383058004} [200]
POST /leases/01a27c5c-5e5e-766b-ae37-adf5f2a19800/nack ["c","k4"]
  -> {"expires_at":1797383058014} [200]
POST /leases/01a27c5c-5e5e-766b-ae37-adf5f2a19800/renew ["c"]
  -> {"expires_at":1797383058024} [200]
POST /leases/01a27c5c-5e5e-766b-ae37-adf5f2a19800/release ["c"]
  -> {"pocket":"queued","lease_id":"01a27c5c-5e5e-766b-ae37-adf5f2a19800"} [200]
PUT /pockets/p/records/k1 [1,"YQ==",9]
  -> {"error":"bad_request","message":"Failed to parse the request body as JSON: trailing characters at line 1 column 11"} [400]
```

At `06e5083` each of them answers 400 `bad_request`. The lease actions were sent under a
lease claimed with the documented body. The messages, without axum's prefix:

```text
an array body   invalid type: sequence, expected a JSON object at line 1 column 0
an array row    records[1]: invalid type: sequence, expected a JSON object at line 1 column 74
a null body     invalid type: null, expected a JSON object at line 1 column 4
```

### Red tests (step 2)

The tests of `06e5083` over the sources of `1d04555`, in a scratch clone. Each failure is
`assert_refused` with left `(200, Null)` and right `(400, String("bad_request"))`:

```text
$ cargo test --locked -p pachinko --test batch_publish; echo "exit $?"
a_publish_with_an_array_body_is_bad_request_and_lands_nothing ... FAILED
a_batch_with_an_array_body_is_bad_request_and_applies_no_row ... FAILED
a_batch_row_as_an_array_is_bad_request_naming_the_row_and_applies_no_row ... FAILED
a_pull_with_an_array_body_is_bad_request_and_claims_nothing ... FAILED
an_ack_with_an_array_body_is_bad_request_and_changes_nothing ... FAILED
a_nack_with_an_array_body_is_bad_request_and_changes_nothing ... FAILED
a_renew_with_an_array_body_is_bad_request_and_changes_nothing ... FAILED
a_release_with_an_array_body_is_bad_request_and_changes_nothing ... FAILED
an_array_body_over_the_cap_is_still_body_too_large ... FAILED
test result: FAILED. 17 passed; 9 failed; 0 ignored; 0 measured; 0 filtered out
exit 101
```

In the last one the 413 assertions hold on both sources; what fails on the old one is the
array at the cap, which must be 400. The tenth test,
`duplicate_fields_and_trailing_tokens_are_bad_request_and_land_nothing`, passes on both: it
holds that the wrapper reads an object as strictly as before.

### Verification block

At `06e5083`, with a clean worktree and `base=origin/quint-spec` at `1d04555`. For the three
`just` recipes, only the result lines of the output are quoted:

```text
$ grep -rn -A 2 'derive(.*Deserialize' crates/pachinko/src/http.rs crates/pachinko/src/http
crates/pachinko/src/http.rs:404:#[derive(Debug, Deserialize)]
crates/pachinko/src/http.rs-405-#[serde(deny_unknown_fields)]
crates/pachinko/src/http.rs-406-struct PublishBody {
--
crates/pachinko/src/http.rs:413:#[derive(Debug, Deserialize)]
crates/pachinko/src/http.rs-414-#[serde(deny_unknown_fields)]
crates/pachinko/src/http.rs-415-struct PullBody {
--
crates/pachinko/src/http/batch.rs:16:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/batch.rs-17-#[serde(deny_unknown_fields)]
crates/pachinko/src/http/batch.rs-18-pub(super) struct BatchBody {
--
crates/pachinko/src/http/batch.rs:23:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/batch.rs-24-#[serde(deny_unknown_fields)]
crates/pachinko/src/http/batch.rs-25-struct BatchRow {
--
crates/pachinko/src/http/leases.rs:15:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/leases.rs-16-#[serde(deny_unknown_fields)]
crates/pachinko/src/http/leases.rs-17-pub(super) struct SettleBody {
--
crates/pachinko/src/http/leases.rs:23:#[derive(Debug, Deserialize)]
crates/pachinko/src/http/leases.rs-24-#[serde(deny_unknown_fields)]
crates/pachinko/src/http/leases.rs-25-pub(super) struct LeaseBody {
exit 0
$ git diff --name-only "${base}...HEAD" | grep -c -F 'crates/pachinko/src/http.rs'
1
exit 0
$ git diff --quiet "${base}...HEAD" -- Cargo.lock Cargo.toml crates/pachinko/Cargo.toml
exit 0
$ just test
Summary [   2.544s] 347 tests run: 347 passed, 0 skipped
test result: ok. 119 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.02s
test result: ok. 6 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.05s
test result: ok. 26 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s
exit 0
$ just test-loadgen
test result: ok. 17 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out
exit 0
$ just check
All checks passed and the worktree is unchanged.
exit 0
$ status_out=$(git status --short) && [ -z "$status_out" ]
exit 0
```

Line coverage in that run was 99.05%.

### Adversarial review T72-1

Two lenses, conformance and breakage, by Codex Sol (`codex exec -m gpt-6.2-sol -s
read-only`), over `origin/quint-spec...fa074e6`. The maintainer named Sol for this round, and
it is also the model `tickets/CONVENTIONS.md` §14 prints today, so nothing was substituted.
The managing agent triaged the findings it accepted inline; the ones it would have rejected
went to a separate subagent. The verdicts are in `ai_tmp/review/T72-1/verdicts.md`. No
finding was high, so there was one round.

| Finding | Severity | Verdict |
| --- | --- | --- |
| The page and changelog promised 400 where the size limit answers 413 first (both lenses) | medium | Valid, reworded |
| Duplicate fields and trailing input had no wire test | low | Valid, test added |
| An array pull under an active lease was not covered | low | Valid, test extended |
| A later derived newtype body would refuse every object | low | Valid, stated in `JsonObject`'s doc comment |
| The page said every decoding error names a row; a trailing comma between rows names `records` | low | Valid, reworded |
| The batch check table left out the content type and called an empty `records` a decoding error | low | Valid, reworded |
| The red output was not saved | low | Valid, quoted above |
| No test tells the `Content-Length` check from the read limit | medium | Valid, on the base before this ticket, handed back |
| The routes table omits 413 for pull and the lease actions | medium | Valid, on the base before this ticket, handed back |
| The watchdog counts the client's time | low | Valid, on the base before this ticket, handed back |
| An older changelog entry says the batch's body is unchanged | low | Valid, on the base before this ticket, handed back |
| A lease test cannot see a reset of the lapse count | low | Invalid: nothing resets the count without changing the mark or the lease, which the test compares |

The fixes are `06e5083`; the block above was run after them.
