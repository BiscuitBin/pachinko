---
id: T48
title: "Bound rank to signed 64-bit integers in the specification, double and tests"
status: todo
depends_on: [T43, T44]
parallel_with: []
branch: ticket/t48-bound-rank-to-signed-64-bit
estimated_size: M
---

# T48: Bound rank to signed 64-bit integers in the specification, double and tests

## Context

`tickets/T44-rank-width-research.md` researched the width of a rank against primary
sources, recorded the evidence in `docs/explanation/prior-art.md` ("Evidence for the
width of a rank"), and put options A to D to the maintainer.

On 2026-12-05 the maintainer ruled:

- **Option A:** bound a rank to a signed 64-bit integer (`-2^63` to `2^63 - 1`,
  `-9223372036854775808` to `9223372036854775807`), carried as a bare JSON number on the
  wire as built.
- **Wire form:** a rank's form on the wire may differ from the specification's bound (if
  a future wire format needs it).
- **Refusal dependency:** this follow-up waits on `tickets/T43-caller-contract.md` for
  the name, check order and HTTP mapping of the refusal of an out-of-range rank. Note:
  T43's current inventory does not yet list an out-of-range rank refusal, so either T43
  must add it or the maintainer must settle its name, precedence and HTTP mapping before
  T48 lands.

`crates/libpachinko` already stores `Rank(i64)` and `crates/pachinko` already
deserialises and serialises `rank: i64` as a bare JSON number (answering `400
bad_request` today for `2^63`, `-2^63 - 1`, `1.5` and `1e3`). `docs/specs/pachinko.allium`
and `double/` still treat a rank as an unbounded integer (notes N03 and N17 in
`double/SPEC-NOTES.md`).

## Goal

`docs/specs/pachinko.allium` states the signed 64-bit bound (`-2^63` to `2^63 - 1`) once
and applies it to `Record.rank`, `Record.held_rank`, `SupersededRecord.rank`,
`DeadLetter.rank` and the `Publish` trigger's `rank`, with the out-of-range refusal named
and ordered per T43. `quint/pachinko.qnt` (and any Quint verification fixtures or
mutants) stays aligned if a publish model has landed by the time T48 runs. `double/`
enforces the bound on `Publish` before any success rule (leaving state and clock
unchanged on both fresh and existing keys) and closes notes N03 (rank half) and N17.
S019's extreme values (`-2^63`, `-2^63 + 1`, `2^63 - 2`, `2^63 - 1` in the library and
double; add `-2^63 + 1` to the HTTP `large_ranks` driver if S019 is claimed over all four
on the wire) become every implementation's boundary, and a new scenario pins the refusal
of a rank just outside the bound (`2^63` and `-2^63 - 1`).

## Non-goals

- No change to `Rank`'s underlying representation (`i64`) or to the bare JSON integer
  encoding of valid ranks on the wire. Only the HTTP refusal response (status or error
  code for out-of-range ranks) may change if T43's refusal contract distinguishes it from
  `400 bad_request`.
- No bound on a position (N03's position note is outside this ruling).
- No change to `docs/explanation/prior-art.md`'s 2026-12-05 evidence table beyond noting
  the ruling if appropriate.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/specs/pachinko.allium` | shared, own lines | Signed 64-bit bound on rank and out-of-range refusal (per T43) |
| `quint/pachinko.qnt` | shared, own lines | Conditional: updated if a publish/rank model has landed; cover endpoints and out-of-range neighbors |
| `quint/` fixtures and mutants (`scripts/verify-quint.sh` or `quint/` test files) | shared, own lines | Conditional: update any affected verification fixtures or contextual mutants if a publish/rank model has landed |
| `crates/libpachinko/src/ids.rs` | shared, own lines | Confirm `Rank` doc comment and doctests cite the specification's signed 64-bit bound |
| `crates/pachinko/src/http.rs` | shared, own lines | Align single-`PUT` out-of-range rank refusal with T43 if needed |
| `crates/pachinko/src/http/batch.rs` | shared, own lines | Align batch out-of-range rank refusal with T43 if needed |
| `crates/pachinko/tests/http.rs` | shared, own lines | Raw JSON wire tests for out-of-range ranks (`2^63`, `-2^63 - 1`, and `1.5`/`1e3` if mapping changes) on both single `PUT` and batch `POST`, plus `i64::MIN + 1` in `large_ranks` |
| `docs/reference/http-api.md` | shared, own lines | Align `rank` and out-of-range refusal text with the specification and T43 |
| `docs/reference/testing.md` | shared, own lines | Update S019 if needed and register the out-of-range rank scenario (resolving catalog ownership for a value `Rank(i64)` cannot carry) |
| `double/pachinko_double/model.py` | shared, own lines | Update rank comment for the signed 64-bit bound |
| `double/pachinko_double/publish.py` | shared, own lines | Enforce `-2^63 <= rank <= 2^63 - 1` before any success rule (including `DropStalePublish`) |
| `double/pachinko_double/queue.py` | shared, own lines | Conditional: only if T43 orders rank validation before publisher identity while joining still exists |
| `double/pachinko_double/refusals.py` | shared, own lines | Add or reuse T43's out-of-range rank refusal |
| `double/pachinko_double/exceptions.py` | shared, own lines | Conditional: export the new refusal class if T43 introduces one |
| `double/tests/test_interface.py` | shared, own lines | Conditional: update exported exception name/count assertions if a new refusal class is exported |
| `double/README.md` | shared, own lines | Conditional: update exported exception list if a new refusal class is exported |
| `double/tests/test_publish.py` | shared, own lines | Remove N03/N17 caveat on S019 and add out-of-range rank tests (fresh and existing keys, unchanged state and clock) |
| `double/tests/test_coverage.py` | shared, own lines | Update scenario count assertion when the new out-of-range scenario is added to `docs/reference/testing.md` |
| `double/SPEC-NOTES.md` | shared, own lines | Record N03 (rank half) and N17 as landed |
| `tickets/README.md` | shared, own lines | T48's Status cell |
| `tickets/T48-bound-rank-to-signed-64-bit.md` | ticket | `status:` and hand-back notes |

## Steps

1. **Worktree and baseline.** Create `ticket/t48-bound-rank-to-signed-64-bit` from `main`
   after T43 and T44 have merged, confirm T43 (or a maintainer ruling) has settled the
   out-of-range rank refusal name, check order and HTTP mapping, run `just initialize`
   (network, authorised), and quote `just check`'s last line as the baseline.
2. **Specification first (`spec-change` skill).** Establish how Allium 3 states a bounded
   integer (`-9223372036854775808` to `9223372036854775807`), state the bound once in
   `docs/specs/pachinko.allium`, and wire the out-of-range refusal per T43 so invalid
   ranks are refused before any success rule (notably `DropStalePublish` on `-2^63 - 1`).
   Run `just check-specs`, `just analyse-specs`, and `just plan-spec pachinko`. Recheck
   `quint/pachinko.qnt` on the landing tree: if a publish/rank model has landed, cover
   both endpoints and out-of-range neighbors, update any affected verification fixtures or
   mutants, and run `just check-quint` and `just verify-quint`.

   **Adversarial review** (`CONVENTIONS.md` §14): over the specification diff.
3. **Double and Rust alignment (`rust-change` skill).** Enforce `-2^63 <= rank <= 2^63 - 1`
   in `double/` with T43's refusal (exporting any new refusal class through
   `exceptions.py`, `test_interface.py`, and `double/README.md`), test unchanged state and
   clock on both fresh and existing keys, update `double/tests/test_coverage.py` and
   `double/SPEC-NOTES.md` for N03 (rank) and N17, and run `just python-double`. Align
   `crates/libpachinko/src/ids.rs`, `crates/pachinko/src/http.rs`,
   `crates/pachinko/src/http/batch.rs`, `docs/reference/http-api.md`, and
   `docs/reference/testing.md` (resolving catalog ownership for an out-of-range rank that
   `Rank(i64)` cannot carry). In `crates/pachinko/tests/http.rs`, add raw JSON tests on
   both single `PUT` and batch `POST` (including a batch with a valid first row and an
   invalid second row, asserting status, error code, precedence and that no prefix applies;
   test `-2^63 - 1`, `1.5` and `1e3` separately if the refusal mapping changes; and assert
   that a quoted in-range rank such as `"9223372036854775807"` is refused on both routes)
   and cover `i64::MIN + 1` in `large_ranks`.
4. **Close.** Set `status: done` here and in `tickets/README.md`, and write the hand-back
   notes. After the closing rebase/merge onto `origin/main`, recheck whether the final
   integrated `quint/pachinko.qnt` models publish and rank; if it does, ensure the rank
   bound and fixtures/mutants are aligned and run `just verify-quint`.

   **Adversarial review** (`CONVENTIONS.md` §14): the whole diff, both lenses. Then use
   the `project-check` skill and run `just check` and `just python-double` (and
   `just verify-quint` whenever the final integrated tree models publish and rank).

   **Authorisation required:** pushing the branch and opening the pull request are each
   asked for separately.

## Acceptance criteria

- `docs/specs/pachinko.allium` states the signed 64-bit rank bound once and names and
  orders the out-of-range refusal per T43; `just check-specs` and `just analyse-specs`
  pass.
- `double/` refuses `2^63` and `-2^63 - 1` with T43's refusal before any success rule
  (unchanged state and clock on fresh and existing keys), accepts `-2^63` and `2^63 - 1`,
  exports any new refusal class on `pachinko_double.exceptions`, and `just python-double`
  passes (including `test_coverage.py` and `test_interface.py`).
- `crates/pachinko/tests/http.rs` tests raw JSON `2^63`, `-2^63 - 1`, and a quoted
  in-range rank (such as `"9223372036854775807"`) on both single `PUT` and batch `POST`
  (verifying status, error code, precedence, and no partial batch prefix applied), and
  `docs/reference/testing.md` registers the scenario with resolved catalog ownership.
- If a Quint publish/rank model has landed on the base tree, `quint/pachinko.qnt` and its
  fixtures/mutants stay aligned and `just verify-quint` passes.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

```bash
set -o pipefail
just check-specs; echo "exit $?"
just analyse-specs; echo "exit $?"
just test; echo "exit $?"
just python-double; echo "exit $?"
just check; echo "exit $?"
# If the final integrated tree models publish and rank in quint/pachinko.qnt, also run:
# just verify-quint; echo "exit $?"
status_out=$(git status --short) && [ -z "$status_out" ]; echo "exit $?"
```

## Hand-back notes

## Open points

- **T43 prerequisite gap:** `tickets/T43-caller-contract.md`'s current inventory omits an
  out-of-range rank refusal. Before T48 starts, either T43 must add it or the maintainer
  must settle its name, check order and HTTP mapping.
- **How Allium 3 states a bounded integer** is established at step 2 under `spec-change`.
- **Catalog ownership for an out-of-range rank:** `docs/reference/testing.md` currently
  maps every catalog row to a Rust library test, whereas `Rank(i64)` makes out-of-range
  values unrepresentable in `libpachinko`. T48 settles how the catalog records the owner
  (for example, wire/double owner or a `compile_fail` doctest).
