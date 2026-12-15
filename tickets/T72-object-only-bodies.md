---
id: T72
title: "Take a JSON object and nothing else: every request body, and every row of a batch, refuses a positional array with 400 bad_request"
status: todo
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
- **Other tickets touch the same files.** `T52` edits `crates/pachinko/src/http/leases.rs`,
  `T60` replaces the publish route, and `T70` adds a field to `PublishBody` and `BatchRow`.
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

None.

## Hand-back notes
