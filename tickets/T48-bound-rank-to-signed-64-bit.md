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

### STOP 1 rulings (maintainer, 2026-12-10)

- **Q1 (1A):** State `valid_rank` once (both decimal bounds in its defining comment),
  require `valid_rank(rank)` on all five `Publish` rules, and add entity invariants
  `RecordRankInRange`, `HeldRankInRange`, `SupersededRankInRange`, and
  `DeadLetterRankInRange`; land them through `double/pachinko_double/invariants.py`,
  `double/tests/test_invariants.py`, the Rust invariant walk/fixture, and Quint, updating
  every invariant count.
- **Q2 (2B):** Place `requires: valid_rank(rank)` first in each `Publish` rule (right
  after `when:`), shifting every existing `rule-failure.<PublishRule>.<N>` tag in
  `crates/libpachinko/tests/queue/{publish,settle,expiry}.rs` to `<N+1>`.
- **Q3 (real bounds, 4 valid + 2 out):** Use `-2^63` / `2^63 - 1` (`-9223372036854775808`
  / `9223372036854775807`) in `quint/pachinko.qnt`; set `pachinko_walk`'s `ranks` to the
  two endpoints, two interior valid values (`0`, `1`), and `-2^63 - 1` / `2^63`; no
  deviation note. Guard `PublishAnsweredByOneRule` and `ShedVersionIsQueued` for
  out-of-range ranks.
- **Q4:** Add a dated note (2026-12-10) at the top of
  `docs/decisions/0022-quint-model-of-the-queue.md`, and adopt **4A** for catalog
  ownership: `compile_fail` doctests on `Rank` in `crates/libpachinko/src/ids.rs` with a
  pinned error code (`compile_fail,E0308`) own scenario `S108`, paired with the wire test
  in `crates/pachinko/tests/http.rs` and the double test in `double/tests/test_publish.py`.
- **`@guarantee PublishRefusals`:** Contains only the `RankOutOfRange` line; `EqualRank`
  stays T52's.

### Authorised files outside `Files touched`

Required by the STOP 1 rulings above:

- `docs/decisions/0022-quint-model-of-the-queue.md` (dated note and counts)
- `double/pachinko_double/invariants.py` and `double/tests/test_invariants.py` (four
  rank-in-range invariants and positive controls)
- `crates/libpachinko/tests/queue/fixture.rs` and
  `crates/libpachinko/tests/queue/invariants.rs` (four rank-in-range invariant checks and
  obligation tags in the walk)
- `crates/libpachinko/tests/queue/publish.rs`, `crates/libpachinko/tests/queue/settle.rs`,
  and `crates/libpachinko/tests/queue/expiry.rs` (24 shifted `rule-failure.<PublishRule>`
  obligation tags)

### Step 2 (commit `bcede6fbdc53bf0bdf369d49f4ff406ab050a98d`)

- `docs/specs/pachinko.allium`: defined `valid_rank(rank)` once in the Vocabulary `Rank`
  entry, added `RecordRankInRange`, `HeldRankInRange`, `SupersededRankInRange` and
  `DeadLetterRankInRange`, added `requires: valid_rank(rank)` first on all five `Publish`
  rules, and added `@guarantee PublishRefusals` (`RankOutOfRange` only) on `Publishing`.
- `quint/pachinko.qnt`, `quint/mutants/`: added `minRank`, `maxRank`, `valid_rank`,
  four new properties (`RecordRankInRange`, `HeldRankInRange`, `SupersededRankInRange`,
  `PublishRefusals_RankOutOfRange`), updated `pachinko_walk` `ranks` (4 valid + 2 out),
  re-cut `qm05-zero-pull-batch.patch`, and added four T48 mutants covering all four
  modelled publish guards.
- `docs/decisions/0022-quint-model-of-the-queue.md`: recorded the 2026-12-10 counts and
  rank domain.
- Manager verified at `bcede6f`: `just check-specs`, `just analyse-specs`,
  `just check-quint`, and `just plan-spec pachinko` all passed (no diagnostics, no
  findings; Quint typechecks). `just verify-quint` and Review 1 (Codex Sol, both lenses)
  running on manager's machine.

### Step 3 (builder sandbox; Step 4 close and Review 1/2 follow)

- `double/`: added `MIN_RANK`, `MAX_RANK`, `valid_rank` (`model.py`), `RankOutOfRange`
  (`refusals.py`, exported first before `EqualRankRefused` in `exceptions.py` and pinned
  in `test_interface.py` and `double/README.md`), enforced `valid_rank(rank)` first on all
  five `Publish` guards and `_publish_refusal` (`publish.py`), registered the four new
  entity invariants (`invariants.py`, 44 total) with positive controls
  (`test_invariants.py`), removed the N03/N17 caveat on S019 and added S108 and
  out-of-range guard checks (`test_publish.py`), updated `test_coverage.py` (106
  scenarios, 44 invariants), `double/README.md`, and `double/SPEC-NOTES.md` (N03 rank
  half and N17 closed). Joining is already gone (decision 0027), so
  `double/pachinko_double/queue.py` needed no change.
- `crates/libpachinko/`: updated `Rank` docs and added `compile_fail,E0308` doctests for
  `2^63` and `-2^63 - 1` owning `S108` and the `.1` `Publish` rule-failure obligations
  (`src/ids.rs`); added the four rank-in-range invariant checks and obligation tags to
  `tests/queue/fixture.rs` and `tests/queue/invariants.rs` (44 invariants); shifted all 24
  existing `rule-failure.<PublishRule>.<N>` tags to `<N+1>` in
  `tests/queue/{publish,settle,expiry}.rs`.
- `crates/pachinko/`: `src/http.rs` and `src/http/batch.rs` already deserialise `rank: i64`
  with `#[serde(deny_unknown_fields)]` and answer `400 bad_request` (refusing the whole
  batch before any row applies), matching decision 0025; no source change needed. Extended
  `large_ranks` (S019) in `tests/http.rs` with `i64::MIN + 1` and both endpoint JSON
  round-trip checks, and added `out_of_range_and_non_integer_ranks_are_refused_with_bad_request`
  (S108) testing `2^63`, `-2^63 - 1`, quoted `"9223372036854775807"`, `1.5`, and `1e3` on
  both single `PUT` and batch `POST`, including precedence before base64 validation,
  unchanged existing records, and no partial batch prefix applied.
- `docs/reference/`: updated `http-api.md` (signed 64-bit rank bound, `RankOutOfRange`
  mapped to `400 bad_request`, whole-batch refusal, decision 0025 link) and `testing.md`
  (44 invariants, 106 scenarios, eighteen `wire` scenarios, `S108` registered).
- Sandbox checks run before pushing Step 3 (all passed with exit 0):
  - `PACHINKO_DOUBLE_SUITE=recipe python3 -B -m unittest discover -s double/tests -t double`:
    312 tests, `OK` (note: sandbox has Python 3.12; `just python-double` checks 3.14+).
  - `cargo fmt --all -- --check`: clean.
  - `cargo clippy --workspace --all-features --all-targets --locked -- -D warnings`: clean.
  - `cargo test --workspace --all-features --locked`: all unit and integration tests pass.
  - `cargo test --doc --workspace --all-features --locked` and
    `cargo test --doc --workspace --locked`: 100 + 6 (`compile_fail`) + 26 doctests pass.
  - `RUSTDOCFLAGS="-D warnings" cargo doc --workspace --all-features --no-deps --locked`:
    clean.
- **MANAGER TO RUN** (tools absent in builder sandbox): `just check` (including `metrics`,
  `coverage`, `check-docs`, `check-specs`, `analyse-specs`, `check-quint`, pre-commit
  hooks/markdownlint/typos), `just python-double`, `just plan-spec pachinko`, and
  `just verify-quint`.

## Open points

- **T43 prerequisite gap:** `tickets/T43-caller-contract.md`'s current inventory omits an
  out-of-range rank refusal. Before T48 starts, either T43 must add it or the maintainer
  must settle its name, check order and HTTP mapping.
- **How Allium 3 states a bounded integer** is established at step 2 under `spec-change`.
- **Catalog ownership for an out-of-range rank:** `docs/reference/testing.md` currently
  maps every catalog row to a Rust library test, whereas `Rank(i64)` makes out-of-range
  values unrepresentable in `libpachinko`. T48 settles how the catalog records the owner
  (for example, wire/double owner or a `compile_fail` doctest).
