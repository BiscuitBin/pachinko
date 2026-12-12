---
id: T48
title: "Bound rank to signed 64-bit integers in the specification, double and tests"
status: done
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
  and `crates/libpachinko/tests/queue/expiry.rs` (26 shifted `rule-failure.<PublishRule>`
  obligation tag lines: 22, 2 and 2)

Swept by the maintainer's Review 2 ruling (2026-12-11), stale lines only:

- `docs/explanation/prior-art.md` (the 2026-12-05 ruling of option A)
- `docs/project/repository-map.md` (44 invariants)
- `docs/how-to/work-with-the-specs.md` (the verify totals)

Required by the maintainer's Stop 2 rulings (2026-12-11):

- `quint/verify.txt` (`pachinko_walk pass-shards=16` and its comment)
- `.github/workflows/ci.yml` (the `quint-part` matrix, 16 pass legs)
- `docs/reference/configuration.md` (the record of `pass-shards`)
- `docs/reference/quality-gates.md` (the `quint-part` row's leg count)
- `tickets/T67-quint-leg-ceiling.md` and its row in `tickets/README.md` (the drafted
  follow-up, T48's reserved id)

Required by the merge of T51 (see "Merge of `origin/quint-spec`" below), and accepted by
the maintainer on 2026-12-11 in place of the acceptance criterion's `http.rs`:

- `crates/pachinko/tests/batch_publish.rs` (the S110 wire test, moved from `http.rs`)

Asked for by the maintainer during the close (2026-12-11), T48's other reserved id:

- `tickets/T68-quint-verify-only-for-quint-work.md` and its row in `tickets/README.md`
  (a draft: run the Quint verification locally, by tools and agents, only for Quint
  work; depends on T56)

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
  findings; Quint typechecks). Review 1 and `just verify-quint` follow below.

### Step 3 (commit `13e13e08caaf1762ec58266ff8ca991de1c68679`, builder sandbox)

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
- `crates/libpachinko/`: updated `Rank` docs and added `compile_fail,E0308` doctests (since
  replaced by Review 2's value-sensitive fences, below) for
  `2^63` and `-2^63 - 1` owning `S108` and the `.1` `Publish` rule-failure obligations
  (`src/ids.rs`); added the four rank-in-range invariant checks and obligation tags to
  `tests/queue/fixture.rs` and `tests/queue/invariants.rs` (44 invariants); shifted all 26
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
- The builder sandbox lacked the full gate's tools; the manager ran `just check`,
  `just python-double`, `just plan-spec pachinko` and `just verify-quint` locally, below.

### Review 1 (checkpoint T48-1, step 2's specification diff, at `bcede6f`)

- Harness and model: Codex `codex exec -m gpt-6.2-sol -s read-only`, both lenses. The
  maintainer asked for Codex Sol in place of the model §14 prints. Triage was by a
  separate subagent, neither reviewer nor author. The verdicts are at
  `ai_tmp/review/T48-1/verdicts.md`.
- Findings and verdicts:
  - T48-C01 / T48-B1 (medium), valid. Quint's endpoint checks used the `valid_rank`
    they test. `PublishAnsweredByOneRule` now states the bound by its literals, and a
    new mutant `t48-valid-rank-refuses-lower-endpoint` is caught by it.
  - T48-C02 / T48-B6 (low), valid. `EveryDropIsVisible` and `NothingLostWhileHeld`
    compared ranks unqualified; both now say "in range (valid_rank)", and the Quint
    header's QM07 line agrees.
  - T48-C03 (low), valid. The Quint header's QM06 entry now names
    `DeadLetterRankInRange`.
  - T48-B2, valid as a risk: a timing to report, not a code fix (measured below).
  - T48-B3 (low), valid. The held mutant now changes `holdRecord`'s `held_rank`, so only
    `HeldRankInRange` can catch it.
  - T48-B4, invalid: one mutant can break only one half of the bound, and
    `PublishAnsweredByOneRule` guards the lower half.
  - T48-B5, invalid: the deferral helper's conjunct copies the Allium rule's first
    `requires`, cannot be observed at its only call site, and QM07 replaces the helper.
- Applied by the builder in `23c0935`. Nothing was handed back.

### Manager gates at `23c09350c6016ad12c9fdef6a0023f252b7abdc8`

```text
$ just check
All checks passed and the worktree is unchanged.
$ just python-double
python-double: Python 3.14.10
Ran 312 tests in 0.950s
OK
$ just verify-quint
verify-quint: pachinko_walk: 43 properties hold for 5 steps, in 10 pass runs
verify-quint: quint: verified in 4397 s: 1 instance, 43 properties, 10 witnesses, 26 mutants, 47 runs, 1 receipt
```

Per part on the manager's Mac (other worktrees' work running; canary 33 s): passes 1
to 10 took 262, 138, 578, 365, 747, 421, 434, 364, 220 and 302 s; the witnesses
10 to 16 s each; the five T48 mutants 11 to 19 s each, each caught by its named
property.

### Review 2 (checkpoint T48-2, the whole diff `6778e9b...23c0935`)

- Harness and model: Codex `codex exec -m gpt-6.2-sol -s read-only`, both lenses, in
  place of the model §14 prints. Triage was by a separate subagent. The verdicts are at
  `ai_tmp/review/T48-2/verdicts.md`. All 14 findings were valid, none high, so no
  second round ran.
- Findings and verdicts:
  - T48-C01 / T48-B01 (medium), valid. `RankOutOfRange` and the invariant witnesses
    formatted the rank in decimal, so `10**4300` raised `ValueError` instead of the
    refusal. They no longer format a huge integer.
  - T48-C02 / T48-B02 (medium), valid. S019, S108 and the invariant controls took their
    bounds from `MIN_RANK` and `MAX_RANK`, so a 32-bit bound passed. They now use
    literal signed 64-bit values.
  - T48-B03 (medium), valid as a risk: pass 5 at 747 s locally projected past decision
    0022's 20-minute ceiling at its 1.9 times CI ratio. Maintainer ruling (2026-12-11):
    measure in CI now. The CI measurement is below.
  - T48-B04 (medium), valid. Stable rustdoc ignores the code in `compile_fail,E0308`,
    and the `i128` annotation made both fences fail for any value. Maintainer ruling
    (2026-12-11), option A, amending Q4's pin: S108's library owner is a plain
    `compile_fail` fence that passes each out-of-range literal straight to `Rank::new`
    (the deny-by-default `overflowing_literals` lint, which has no error code), beside a
    positive control that both endpoint literals compile.
  - T48-B05 (low), valid. `large_ranks` now batches both endpoints through
    `POST /records`.
  - T48-B06 (low), valid. S013 carried `rule-failure.PublishIntoNewPocket.2` without
    exercising it, which predates T48; the tag is removed and S012 owns it.
  - T48-C03 (low), valid in part. The `http-api.md` and Allium reflows rewrote lines T46
    and T52 also edit; the base lines are restored and the bound has lines of its own.
    The double's `_publish_refusal` docstring no longer credits `EqualRankRefused` to
    `PublishRefusals`.
  - T48-C04 (low), valid. The held-record Publish paragraph is qualified by
    `valid_rank`.
  - T48-C05 (low), valid. The N03 and N17 headings and `prior-art.md`'s rank-width
    introduction now state the bound.
  - T48-C06 (low), valid in part. `testing.md` and `repository-map.md` now count 44
    invariants. Its claims about refusals and the `S0NN` example are invalid: the
    library has no `RankOutOfRange`, and S100 to S107 predate T48.
  - T48-C07 (low), valid. The how-to's verify totals are 43 properties, 26 mutants and
    47 runs, or 56 runs over 12 receipts.
  - T48-C08 (low), valid. The status and the open points are set in this commit.
- Handed back and ruled (2026-12-11): B03 (measure in CI), B04 (option A), and the
  sweep of `prior-art.md`, `repository-map.md` and `work-with-the-specs.md` (all three).
- Applied by the manager in `4192adb`, from the triage's tested patches and text fixes.

### Manager gates at `4192adb72504af67669b6ff18db20f992f59e84e`

```text
$ just check-specs
allium check: 1 specifications, no diagnostics and no findings.
$ just analyse-specs
allium analyse: 1 specifications, no diagnostics and no findings.
$ just python-double
Ran 315 tests in 0.155s
OK
$ just check
All checks passed and the worktree is unchanged.
```

`4192adb` changes no file under `quint/`, so the `just verify-quint` run at `23c0935`
stands for it.

### CI measurement of the Quint legs (B03), at `23c0935`

Run `48870564840`, `ci.yml` started by `workflow_dispatch` on this branch at `23c0935`
(the maintainer's 2026-12-11 ruling), whole `quint-part` job times. The base column is
run `48710059120` on `quint-spec` at `6778e9b`; shards are cut by position, so a shard's
properties differ between the two columns.

| Leg | T48 | Base |
| --- | --- | --- |
| pass-1of10 | 534 s | 835 s |
| pass-2of10 | 306 s | 849 s |
| pass-3of10 | 961 s | 837 s |
| pass-4of10 | 512 s | 595 s |
| pass-5of10 | 1663 s | 292 s |
| pass-6of10 | 808 s | 367 s |
| pass-7of10 | 573 s | 870 s |
| pass-8of10 | 688 s | 277 s |
| pass-9of10 | 269 s | 695 s |
| pass-10of10 | 481 s | 194 s |
| witnesses | 291 s | 290 s |
| mutants-1of1 | 977 s | 709 s |

Pass 5 (`HeldVersionNotNewer`, `OutstandingOnlyWhileLeased`,
`effect_PullClaimsFrontPocket`, `PublishAnsweredByOneRule`) spent 1558 s in
`just verify-quint-part` after 88 s of setup: 27.7 minutes in all, over decision 0022's
20-minute ceiling and within 2.3 minutes of the job's 30-minute timeout. Every other leg
finished under 17 minutes. This stops and reports, as decision 0022 requires.

### STOP 2 rulings (maintainer, 2026-12-11)

- Each of the 43 properties was timed alone on the manager's Mac, at `23c0935`,
  one at a time with no other Apalache running: 40 to 291 s, 4173 s in all. The dearest
  are `HeldSetStableUntilLeaseEnds` (291 s), `ShedVersionIsQueued` (223 s) and
  `PublishAnsweredByOneRule` (209 s). The slowest shard's properties, summed alone,
  for each count:

  | `pass-shards` | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | slowest shard (s) | 625 | 586 | 529 | 701 | 591 | 449 | 427 | 451 | 519 | 551 | 467 | 421 |

- The outside read was Neon (`agy --model gemini-4-neon-high --mode plan`), on alignment
  with decision 0022, `quint/verify.txt`, `ci.yml` and ruling Q3. It found that raising
  `pass-shards` is supported, while narrowing the ranks, raising the timeout or lowering
  `max-steps`, and hand-listed shards are forbidden. Reordering across sections is
  forbidden too. Neon picked 14, which the table refutes.
- **Q1 (A): `pachinko_walk pass-shards=16`.** The `quint-part` matrix now has 18 legs:
  16 pass shards, the witnesses and the mutants.
- **Q2: draft T67** (`tickets/T67-quint-leg-ceiling.md`). It enforces the ceiling in CI,
  depends on T56, and leaves the shard count and the cut to T56's Stop 1.

### Merge of `origin/quint-spec` (T51), commit `d864e81`

T51 merged into `quint-spec` first (`2df967e`), so T48 merged it and moved its own lines:

- **Scenario id.** T51 took S108 and S109, so T48's out-of-range rank scenario is
  **S110**. Its tags in `ids.rs`, the double's `test_publish.py`, the wire test,
  `SPEC-NOTES.md` and `testing.md` say S110. The notes above that say S108 predate the
  merge.
- **Counts.** There are 108 scenarios, eighteen of them `wire`. The double's exception
  list holds 10, 7 and 12 names, and its README counts 108.
- **Conflicts resolved.**
  - The Quint header keeps T51's wording, plus T48's `DeadLetterRankInRange` line and
    its "in range" qualifier on DeferBehindHeldVersion.
  - The double's Publish docstrings and imports carry both changes.
  - The findings diagram has T51's node `r11` and T48's node, renumbered `r12`.
- **The model is unchanged in shape.** T51 added no Quint property, so the 43
  properties keep their order and the Stop 2 table still holds. Every mutant patch
  applies to the merged model (`git apply --check`).
- **`metrics` after the merge.** `crates/pachinko/tests/http.rs` counted 1012 lines,
  over the 1000 rustqual allows a test file. The S110 wire test moved, unchanged in
  substance, to `crates/pachinko/tests/batch_publish.rs`, whose raw-JSON client it fits.
  The existing record there is rank 1 in pocket `a`. `testing.md`'s S110 row points
  there.

### Gates after the merge, at `a6101ef6aaab7e50df193507cd5d67410ff96ae0`

```text
$ just check
All checks passed and the worktree is unchanged.
$ just python-double
Ran 317 tests in 0.160s
OK
$ just verify-quint
verify-quint: quint: verified in 4307 s: 1 instance, 43 properties, 10 witnesses, 26 mutants, 53 runs, 1 receipt
```

The local run shared the Mac with another worktree's Apalache, so its times are high.
The 16 passes took 59 to 441 s each, and all 26 mutants were caught.

CI run `48890635306`, started by `workflow_dispatch` at `a6101ef` (Stop 2's confirmation),
ended `success`: every leg, the `quint` join and `check`. The join printed
`verify-quint: quint: verified in 6864 s: 1 instance, 43 properties, 10 witnesses, 26
mutants, 68 runs, 18 receipts`. Whole job times:

| Leg | Time |
| --- | --- |
| pass-1of16 | 283 s |
| pass-2of16 | 225 s |
| pass-3of16 | 623 s |
| pass-4of16 | 453 s |
| pass-5of16 | 525 s |
| pass-6of16 | 691 s |
| pass-7of16 | 170 s |
| pass-8of16 | 410 s |
| pass-9of16 | 712 s |
| pass-10of16 | 302 s |
| pass-11of16 | 594 s |
| pass-12of16 | 284 s |
| pass-13of16 | 307 s |
| pass-14of16 | 593 s |
| pass-15of16 | 287 s |
| pass-16of16 | 204 s |
| witnesses | 230 s |
| mutants-1of1 | 698 s |

The slowest leg took 712 s (11.9 minutes), against 1663 s for `pass-5of10` before.
Every leg is under decision 0022's 20 minutes.

### Close

`git fetch origin` before the closing review: `origin/quint-spec` was still `6778e9b`, so
nothing was merged then. T51 merged afterwards, and T48 merged it at `d864e81` (above).

## Open points

- **Settled:** the T43 prerequisite by decision 0025 (point 2: `RankOutOfRange`, first
  among a publish's refusals, 400 `bad_request`, one bad row refusing the whole batch);
  Allium 3's bounded integer as the `valid_rank` black box defined once under Vocabulary
  with both decimal bounds; catalog ownership as a value-sensitive `compile_fail`
  doctest on `Rank` (S110, numbered S108 until T51's merge), with the wire and double
  tests beside it.
- **For whichever of T46, T47, T51 and T52 merges after T48:** T47's five
  `when: Publish(...)` lines sit next to T48's `requires: valid_rank(rank)`, which ruling
  Q2 put first; T46 and T48 each add a findings-diagram node `r11` to
  `double/SPEC-NOTES.md`, so the lane that merges second renumbers its own; T46 shares
  count lines with T48 in decision 0022, `testing.md`, `double/README.md` and the
  double's tests, and T51 shares lines in `testing.md` and `quint/pachinko.qnt`. T52 adds `EqualRank`'s line to `@guarantee PublishRefusals`.
- **Other lanes' tickets cite the old shard count:** `tickets/T53-pockets-as-object-storage.md`
  and `tickets/T60-record-names-and-put-route.md` quote `pass-shards=10`, which is 16 since
  Stop 2. They are other lanes' files and are not edited here.
- **Outside T48:** the `compile_fail,E0600` fence in `config.rs` and the
  `compile_fail,E0277` fence in `queue.rs` predate T48 and have the same stable no-op:
  rustdoc checks no error code on stable, so any compile error satisfies them.
