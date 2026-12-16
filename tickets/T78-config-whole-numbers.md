---
id: T78
title: "Refuse non-whole-number config values in the Python double"
status: todo
depends_on: []
parallel_with: []
branch: ticket/t78-config-whole-numbers
estimated_size: S
---

# T78: Refuse non-whole-number config values in the Python double

## Context

In the late breakage review of `tickets/T47-start-rule-and-config-bounds.md` ("Corrections
of 2026-12-12", item B1, line 1785), Codex found that the Python double admits a `Config`
with a fractional pull-batch limit (`Config(max_pull_batch=1.5)`), which then crashes a
later pull with `TypeError`. B1 predated T47 and changed what the double refuses, so T47
deferred it to the maintainer. This ticket carries B1.

This ticket runs from and lands in `quint-spec`, not `main`: `tickets/CONVENTIONS.md` §11
says `main`, but `double/` and T47 exist only on `quint-spec`, as for T48 and T67. T47 is
already merged on `quint-spec`, which is why `depends_on` stays empty (`[]`).

### What exists today

Every path, line number and measurement below was checked against `origin/quint-spec`
head `9fd59fc`.

- **Double config and start path.**
  - `double/pachinko_double/config.py:27-36` defines
    `broken_bounds(values: _ConfigBounds) -> tuple[str, ...]`, which checks the five
    bounds in the specification's declared order (`ExpiryLimitPositive`,
    `PullBatchPositive`, `LeaseTtlNonNegative`, `SupersededTtlNonNegative`,
    `DeadLetterTtlNonNegative`) using bare `>= 1` and `>= 0` comparisons with no type
    check.
  - `Config` (`double/pachinko_double/config.py:39-50`) calls `broken_bounds(self)` in
    `__post_init__` and raises `ConfigRefused(broken)` (`double/pachinko_double/refusals.py:16-24`,
    which stores `invariants: tuple[str, ...]` and formats
    `f"the config breaks {', '.join(invariants)}"`).
  - `start.START` (`double/pachinko_double/start.py:24, 72-79, 87-93`) calls
    `broken_bounds(view.config)` in both `_start_deployment_guard` and `_start_refusal`,
    and `Queue.__init__` (`double/pachinko_double/queue.py:260-263`) dispatches
    `start.START`.
  - `ConfigValues` (`double/pachinko_double/inspection.py:42-58`) deliberately accepts
    any value without validation so hand-built snapshots and `start.START` tests can pass
    invalid configs.
  - `StartRuleTest.test_it_requires_no_queue_and_the_bound_of_each_config_invariant`
    (`double/tests/test_coverage.py:234-247`) calls
    `broken_bounds(config(**{field.name: -1 for field in dataclasses.fields(Config)}))`,
    asserts `len(broken) == 5`, looks up each returned name as `invariant <name>` in
    `docs/specs/pachinko.allium`, and asserts those five bounds in that order match
    `StartDeployment`'s `requires:` lines after `Queues.count = 0`.
  - `double/pachinko_double/invariants.py:228-255` implements the five config invariants
    by comparing `s.config.<field> >= 1` or `>= 0` directly; it does not call
    `broken_bounds`, even though `double/pachinko_double/config.py:8-9` states that "the
    invariant checker reads the same five bounds from every snapshot". In addition,
    `ExpiriesWithinLimit` (`double/pachinko_double/invariants.py:99-103`) runs earlier in
    `REGISTRY` and compares `p.consecutive_expiries <= s.config.max_consecutive_expiries`,
    so on a populated snapshot such as `BASE` (`double/tests/test_invariants.py:37-45`)
    with `max_consecutive_expiries=None` or `"5"`, `ExpiriesWithinLimit` raises
    `TypeError` before `ExpiryLimitPositive` can report. By contrast, the four rank
    invariants (`double/pachinko_double/invariants.py:109-122, 181-199`) call
    `valid_rank`.
  - `double/pachinko_double/pull.py:88-92, 105-107` computes the batch via
    `oldest(queued, min(limit, view.config.max_pull_batch))`, which slices `[:n]`.
- **Measured behaviour at `9fd59fc`.** Measured on Python 3.14.10 via the probe below.
  `Config(...)`, identical across all five fields unless noted:

  | Value | Result today |
  | --- | --- |
  | `1.5`, `2.0`, `True`, `float("inf")` | admitted on all five fields |
  | `0.5` | admitted on the three TTLs; `ConfigRefused` naming the field's bound on the two counts |
  | `False` | admitted on the three TTLs; `ConfigRefused` naming the field's bound on the two counts |
  | `float("nan")`, `float("-inf")`, `-0.5` | `ConfigRefused` naming the field's bound on all five fields |
  | `None`, `"5"`, `timedelta(seconds=1)` | bare `TypeError` from `>=` in `broken_bounds`, not a refusal |

  With three records queued in one pocket, `Queue.pull("c1", limit)` against a
  `max_pull_batch` cap:

  | `max_pull_batch` | `limit = 1` | `limit = 2` | `limit = 10` |
  | --- | --- | --- | --- |
  | `1.5` | batch of 1 | `TypeError: slice indices must be integers …` | same `TypeError` |
  | `2.0` | batch of 1 | batch of 2 (`min(2, 2.0)` returns `int` `2`) | same `TypeError` |
  | `True` | batch of 1 | batch of 1 (cap read as `1`) | batch of 1 (cap read as `1`) |

  T47 B1's "a later pull fails" therefore occurs only when `max_pull_batch < limit` so
  that `min(limit, view.config.max_pull_batch)` returns the cap. An integral float such
  as `2.0` is not harmless: it crashes `oldest` (`pull.py:92`) as soon as the cap binds.

  Reproducible command (requires the Python 3.14 interpreter in the pixi environment;
  older system interpreters such as Python 3.9 fail on the `type` aliases):

  ```sh
  PYTHONPATH=double python -B -c '
  from datetime import timedelta
  from pachinko_double import Config, Queue
  from pachinko_double.effects import FakeClock, SequentialLeaseIds
  from pachinko_double.refusals import ConfigRefused

  fields = ("max_consecutive_expiries", "max_pull_batch", "lease_ttl", "superseded_ttl", "dead_letter_ttl")
  values = (1.5, 2.0, True, float("inf"), 0.5, False, float("nan"), float("-inf"), -0.5, None, "5", timedelta(seconds=1))
  for value in values:
      results = []
      for field in fields:
          try:
              Config(**{field: value})
              results.append("ok")
          except ConfigRefused as err:
              results.append("refused:" + ",".join(err.invariants))
          except TypeError:
              results.append("TypeError")
      print(f"{value!r} -> {results}")

  for cap in (1.5, 2.0, True):
      results = []
      for limit in (1, 2, 10):
          queue = Queue(Config(max_pull_batch=cap), clock=FakeClock(0), lease_ids=SequentialLeaseIds())
          for key in ("a", "b", "c"):
              queue.publish("p", key, 1, b"x")
          try:
              batch = queue.pull("c1", limit)
              results.append(f"len={len(batch.records)}")
          except TypeError as err:
              results.append(f"TypeError: {err}")
      print(f"cap={cap!r} -> {results}")
  '
  ```

- **Precedent in the double.** `valid_rank` (`double/pachinko_double/model.py:37-39`)
  checks `isinstance(rank, int) and not isinstance(rank, bool) and MIN_RANK <= rank <= MAX_RANK`.
  `test_a_rank_that_is_not_an_int_is_refused_as_out_of_range`
  (`double/tests/test_publish.py:216-224`) tests `1.5`, `5.0`, `"5"` and `None`, asserts
  each raises `RankOutOfRange` (the bound's own refusal), and carries no `# scenario:`
  tag (still enforced as collected and passed by `TestDefRunTest`,
  `double/tests/test_coverage.py:261-274`).
- **Placement and why `StartRuleTest` still holds.** Placing the whole-number check
  (`isinstance(value, int) and not isinstance(value, bool)` evaluated before `>= 1` or
  `>= 0`) inside `broken_bounds` (`double/pachinko_double/config.py:27-36`) covers both
  `Config(...)` and `start.START` (including direct dispatch on a hand-built
  `ConfigValues`) in one place without restricting `ConfigValues` itself. `broken_bounds`
  continues to return a subset of the exact five specification invariant names in
  declared order, so `StartRuleTest` (`double/tests/test_coverage.py:234-247`), which
  passes `-1` for every field, still receives all five names in order and still passes.
- **Specification, Quint, Rust and catalog need no change.**
  - **Specification (`docs/specs/pachinko.allium:359-365, 393-408, 1338-1373, 1523-1538`).**
    `config` already types `max_consecutive_expiries` and `max_pull_batch` as `Integer`
    (whole numbers) and the three TTLs as `Duration` (resolution left to each
    implementation, `double/SPEC-NOTES.md:1018-1037` N01). `StartDeployment`, the five
    config invariants and `StartRefusals` already specify the five bounds and
    `ConfigRefused`.
  - **Quint (`quint/pachinko.qnt:59-61, 289-296, 830-831`).** Models only
    `const max_pull_batch: int` (statically typed integer; Quint has no floats and
    booleans cannot inhabit `int`) with `max_pull_batch >= 1` in `init` and
    `PullBatchPositive`.
  - **Rust (`crates/libpachinko/src/config.rs:73-86, 124-129, 312-345` and
    `crates/pachinko/src/config.rs:287-316, 339-424`).** `libpachinko::Config` stores the
    two counts as `u32` (statically excluding fractions, booleans and non-numbers) and
    the three TTLs as `std::time::Duration` (which intentionally admits sub-millisecond
    durations; whole milliseconds is the double's own choice, N01). In `crates/pachinko`,
    `signed_millis` (`:392-405`) and `signed_count` (`:411-424`) parse each spec flag
    with `value.parse::<i128>()` (plus `is_negative_integer` on `NegOverflow`,
    `:382-386`): well-formed negative integers record a negative bound marker and reach
    `ConfigRefused`, whereas any non-integer (`1.5`, `2.0`, `true`, `abc`) fails
    `i128::from_str` and returns `ServeError::Usage` (per T47's Q2 answer in
    `tickets/T47-start-rule-and-config-bounds.md:1074-1076`, and
    `docs/reference/configuration.md:19-36`, "Service flags").
  - **Catalog (`docs/reference/testing.md:198-321`).** Holds 113 scenarios (`S001` to
    `S115`, with `S009` and `S010` retired; next free id on `9fd59fc` is `S116`). Every
    catalog row requires a Rust owning test (`testing.md:198-200`). Enforcing whole
    integers against Python's dynamic types is double-only, like
    `double/tests/test_publish.py:216-224`.
- **Gate placement.** `just python-double` (`Justfile:688-690`) runs outside `just check`
  and CI (`double/README.md:14`, `tickets/T47-start-rule-and-config-bounds.md:1786` B2),
  so this ticket runs it by name.

## Goal

The Python double refuses, at `Config(...)` construction and in `start.START`, any
configuration field that is not a whole number, using `ConfigRefused` (or the refusal
shape Stop 1 rules) with every failing bound named in the specification's declared order,
tested across all five fields, and aligned with the invariant checker and double notes as
Stop 1 rules.

## Non-goals

- No change to `docs/specs/pachinko.allium`, `quint/`, `crates/libpachinko/`,
  `crates/pachinko/`, `docs/reference/testing.md` or any handbook page under `docs/`
  (unless Stop 1 explicitly widens scope).
- No change to `ConfigValues` accepting arbitrary values for hand-built snapshots.
- No change to `just check` or CI to add `just python-double`.
- No new config fields, defaults, or bounds beyond enforcing whole numbers on the five
  existing fields.

## Files touched

| Path | Class | Change |
| --- | --- | --- |
| `double/pachinko_double/config.py` | shared, own lines | Whole-number check in `broken_bounds` (shared by `Config.__post_init__` and `start.START`); update module docstring to match |
| `double/pachinko_double/invariants.py` | shared, own lines (if Stop 1 rules Option 6A, recommended) | Five config invariants (`:228-255`) share the whole-number bound check with `config.py`; `ExpiriesWithinLimit` (`:99-103`) skips its comparison when `max_consecutive_expiries` is not a whole number |
| `double/pachinko_double/refusals.py` | shared, own lines (only if Stop 1 rules Option 1B) | Extend `ConfigRefused` if Stop 1 adds wrong-type detail |
| `double/tests/test_config.py` | shared, own lines | Red, then green tests for all five fields (fractions, integral floats, `bool`, `inf`/`-inf`/`nan`, non-numbers), mixed bad configs in declared order (including the three-field `0` / `None` / `0.5` case through both `Config(...)` and `start.START`), boundary `int` values, and `start.START` direct dispatch |
| `double/tests/test_invariants.py` | shared, own lines (if Stop 1 rules Option 6A, recommended) | Hand-built snapshot controls (both empty snapshots and a populated snapshot such as `BASE`, built with `config(...)`) showing non-whole config values violate the config invariants without raising `TypeError` |
| `double/SPEC-NOTES.md` | shared, own lines | Update N09 and N01 (and the dated rulings table if Stop 1 records a ruling) |
| `double/README.md` | shared, own lines | Update the config/start note (`:422-425`) and duration note (`:454-456`) where the change makes them incomplete |
| `tickets/README.md` | shared, own lines | T78's `Status` cell |
| `tickets/T78-config-whole-numbers.md` | ticket | `status:` and hand-back notes |

## Steps

Adversarial review follows `CONVENTIONS.md` §14. `double/**` and `tickets/**` are exempt
from CI's Quint verification (`scripts/quint-exempt-paths.txt:30, 34`), so this ticket
runs no `just verify-quint`.

0. **Worktree and baseline (`plan-change` skill).** Run `git fetch origin` (network,
   authorised by this step), confirm `tickets/T78-config-whole-numbers.md` exists on
   `origin/quint-spec`, create branch `ticket/t78-config-whole-numbers` and its worktree
   from `origin/quint-spec`, and run `just initialize` (network, authorised by this step).
   Run `just check` and `just python-double` on the untouched worktree and quote both
   outputs as the baseline. Re-read Context against the landing base. **Stop:** if
   `tickets/T78-config-whole-numbers.md` is not on the `origin/quint-spec` base, if
   either baseline command is red, or if any Context fact has moved.
1. **Stop 1: maintainer rulings on Open points (`plan-change` skill).** Put every open
   point below that is not yet ruled to the maintainer, recommendation first, and
   **Stop** until each is answered. Quote every ruling, dated, in Hand-back notes before
   editing any code. **Stop:** if a ruling asks to change a path outside `Files touched`
   (such as `docs/specs/`, `crates/` or `docs/reference/testing.md`), confirm the scope
   expansion before making those edits.
2. **Red tests first, then the fix (no skill in `.agents/skills/` covers Python under
   `double/`; `rust-change` is for `crates/`).**
   - Add the new tests to `double/tests/test_config.py` (and
     `double/tests/test_invariants.py` if Option 6A is ruled) covering every ruled case
     across all five fields, boundary `int` values still admitted, direct
     `dispatch(start.START, ...)` on non-whole `ConfigValues` creating no queue, and a
     mixed bad config that no short-circuit can pass: `max_consecutive_expiries=0`,
     `max_pull_batch=None` and `dead_letter_ttl=0.5` must raise `ConfigRefused` naming
     exact bounds `("ExpiryLimitPositive", "PullBatchPositive", "DeadLetterTtlNonNegative")`
     in that order, both from `Config(...)` and from `dispatch(start.START, ...)` on
     `config(max_consecutive_expiries=0, max_pull_batch=None, dead_letter_ttl=0.5)` with
     `outcome.created is None`. Under Option 6A, add invariant controls on a populated
     snapshot such as `BASE` (`double/tests/test_invariants.py:37-45`) as well as empty
     snapshots, using `config(...)` (`double/tests/fixtures.py:39-41`). Run
     `just python-double` on the unpatched tree as the **positive control** and quote its
     non-zero failure output in Hand-back notes.
   - Implement the fix in `double/pachinko_double/config.py` (and `invariants.py` under
     Option 6A, including `ExpiriesWithinLimit` skipping its comparison when
     `max_consecutive_expiries` is not a whole number while leaving every whole-number
     limit, `0` and negatives included, unchanged; or `refusals.py` under Option 1B),
     keeping `ConfigValues` permissive and `StartRuleTest` green. Re-run
     `just python-double` and confirm all tests pass.
   - **Stop:** if the repair needs an edit outside `Files touched` (`CONVENTIONS.md` §11),
     not when a failing test merely sits in another file.
3. **Notes and docstrings (`review-change` skill).** Update `double/SPEC-NOTES.md` (N09,
   N01, and the dated rulings table if applicable), `double/README.md` (`:422-425`,
   `:454-456`), and any docstring the change makes false (including
   `double/pachinko_double/config.py:3-9`). Use `review-change` to review the full diff
   against the specification, invariants, tests and notes. Run `just python-double`
   (which also checks `double/README.md`'s doctests) and `just check-docs`. **Stop:** if
   any handbook page under `docs/` needs an edit.
4. **Close (`project-check` skill; `fix-quality` if a gate fails).** Run
   `git fetch origin` (network, authorised by this step) and rebase onto or merge
   `origin/quint-spec` (`CONVENTIONS.md` §11).

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T78-1, before the final
   commit: over the whole diff against `origin/quint-spec`, both lenses (`conformance`
   and `breakage`). Because this ticket is `estimated_size: S`, triage may be inline by
   the executing agent, except that any finding the executing agent would mark invalid
   must go to a separate triage subagent (neither reviewer nor executing agent). Apply
   valid fixes within `Files touched`, hand back any out-of-scope finding, and record the
   review in Hand-back notes.

   Because quoting a run inside this ticket changes the commit SHA, close in two commits:
   first run the Verification block below on the last commit that changes `double/` and
   quote its output in Hand-back notes headed by that commit SHA; then set `status: done`
   in `tickets/T78-config-whole-numbers.md` and `tickets/README.md`, commit the notes and
   status update, and rerun `just check` and `git status --short` on that notes commit,
   reporting that final run to the maintainer rather than editing the ticket again.

   **Authorisation required (Stop):** pushing the branch and opening the pull request are
   each separately authorised (`AGENTS.md`, `CONVENTIONS.md` §11). Stop and ask for each
   by name before running it.

## Acceptance criteria

- Every Open point's ruling from Stop 1 is quoted with its date in Hand-back notes.
- Positive control: Hand-back notes quote `just python-double` failing on the new tests
  before the fix is applied.
- Each of the five `Config` fields (`max_consecutive_expiries`, `max_pull_batch`,
  `lease_ttl`, `superseded_ttl`, `dead_letter_ttl`) has tests proving that non-whole
  values ruled at Stop 1 are refused with `ConfigRefused` (or the ruled refusal) at both
  `Config(...)` and `start.START`, that mixed bad configs name every failing bound in
  declared order (including `max_consecutive_expiries=0`, `max_pull_batch=None` and
  `dead_letter_ttl=0.5` naming exactly `ExpiryLimitPositive`, `PullBatchPositive`,
  `DeadLetterTtlNonNegative` from both `Config(...)` and `start.START` on a `ConfigValues`
  with `outcome.created is None`), and that boundary `int` values (`1` for counts, `0` for
  TTLs) remain admitted.
- If Stop 1 ruled Option 6A, `invariants.check` reports the matching config invariant on
  both empty snapshots and a populated snapshot such as `BASE` (built with `config(...)`)
  with non-whole config values without raising `TypeError`, while `ExpiriesWithinLimit`
  keeps its existing behaviour for every whole-number limit (`0` and negatives included).
- `StartRuleTest`, `TestDefRunTest` and `test_interface.py` pass unchanged, and
  `just python-double` passes.
- `double/SPEC-NOTES.md`, `double/README.md` and every touched docstring match the
  landed behaviour.
- Checkpoint T78-1 ran per `CONVENTIONS.md` §14 (inline triage at size S, with any
  rejected finding sent to a separate subagent) and every valid in-scope finding is fixed.
- Hand-back notes quote the Verification block headed by the last commit that changes
  `double/`; on the closing notes commit, `just check` ends with
  `All checks passed and the worktree is unchanged.` and `git status --short` prints
  nothing, reported to the maintainer.

## Verification

Before applying the fix (Step 2 positive control), run `just python-double` with only the
new tests added and confirm it exits non-zero with the new tests failing; quote that
output in Hand-back notes.

Run the block below on the last commit that changes `double/` and quote its full output
in Hand-back notes headed by `git rev-parse --short HEAD`. Under `set -euo pipefail`, any
failing check exits non-zero immediately without masking its status (T47 B3), and
`just python-double` runs by name because neither `just check` nor CI runs it (T47 B2).
After committing Hand-back notes and `status: done`, rerun `just check` and
`git status --short` on that notes commit and report the output to the maintainer rather
than editing the ticket again:

```bash
set -euo pipefail
just python-double
printf 'python-double: exit 0\n'
just check-docs
printf 'check-docs: exit 0\n'
just check
printf 'check: exit 0\n'
status_out=$(git status --short)
test -z "$status_out"
printf 'git status --short: empty, exit 0\n'
```

## Hand-back notes

## Open points

Each point is ruled by the maintainer at Step 1 (Stop 1) before any code is written.

1. **What `ConfigRefused` reports for a non-whole number, and mixed bad configs (Stop 1).**
   - **Option 1A (Recommended):** Name the field's own specification bound in
     `ConfigRefused.invariants` (reading "not a whole number" as failing the field's
     bound in `broken_bounds`). A mixed config that no short-circuit can pass —
     `max_consecutive_expiries=0`, `max_pull_batch=None` and `dead_letter_ttl=0.5` —
     names every failing bound in declared order
     (`("ExpiryLimitPositive", "PullBatchPositive", "DeadLetterTtlNonNegative")`), both
     from `Config(...)` and from `start.START` on a `ConfigValues` (with
     `outcome.created is None`). Matches `StartRefusals`'s closed list of five bound
     names (`docs/specs/pachinko.allium:1531-1536`), preserves `StartRuleTest`, keeps
     `ConfigRefused.invariants` uniform with decision 0025, and follows the double's own
     `RankOutOfRange` precedent (`model.py:37-39`, `test_publish.py:216-224`).
   - **Option 1B:** Extend `ConfigRefused` (message or field) to distinguish wrong-type
     fields from out-of-range integers while still listing every bad field in declared
     order. Departs from `StartRefusals` and decision 0025's documented payload and from
     `RankOutOfRange`.
   - **Option 1C:** Raise `TypeError` instead of `ConfigRefused`, matching a Rust
     compile-time type error and the service CLI's `ServeError::Usage`
     (`crates/pachinko/src/config.rs:392-424`, `docs/reference/configuration.md:19-36`).
     Splits mixed bad configs so callers do not receive `ConfigRefused` naming every
     broken bound, switches `float("nan")` and `-0.5` from `ConfigRefused` to
     `TypeError`, and diverges from `RankOutOfRange`.
2. **TTLs as whole milliseconds (Stop 1).** In `docs/specs/pachinko.allium:359-365` and
   `crates/libpachinko/src/config.rs:76-85`, only `max_consecutive_expiries` and
   `max_pull_batch` are `Integer` / `u32`; the three TTLs are `Duration` /
   `std::time::Duration`, which can hold sub-millisecond durations. Whole milliseconds is
   the double's own choice (spec note N01, `double/SPEC-NOTES.md:1018-1037`).
   - **Option 2A (Recommended):** Refuse non-whole-number TTLs (`lease_ttl`,
     `superseded_ttl`, `dead_letter_ttl`) as well, justified by N01 so timestamps and
     durations remain exact `int` milliseconds and `at + ttl` never turns into a `float`
     or `inf`.
   - **Option 2B:** Refuse non-whole numbers only on the two `Integer` counts and admit
     finite non-negative floats on the three TTLs. Breaks N01's exact-integer-millisecond
     guarantee.
3. **`bool` values (`True`, `False`) (Stop 1).**
   - **Option 3A (Recommended):** Refuse `bool` on all five fields
     (`isinstance(value, int) and not isinstance(value, bool)`), matching `valid_rank`
     (`model.py:39`). In Allium `Boolean` is distinct from `Integer` and `Duration`, and
     admitting `True` as `1` (or `False` as `0` ms) is a Python `bool`-subclasses-`int`
     quirk.
   - **Option 3B:** Admit `bool` as `int`. Breaks type separation and diverges from
     `valid_rank`.
4. **Integral floats (`2.0`, `1.0`, `0.0`) (Stop 1).**
   - **Option 4A (Recommended):** Refuse integral floats on all five fields. Matches
     `Integer` on the counts and N01 on the TTLs, eliminates the measured `TypeError`
     when `max_pull_batch=2.0` binds in `pull.py:92`, prevents `float` timestamps from
     `at + 0.0`, and matches `test_publish.py:220` (refusing `5.0`).
   - **Option 4B:** Accept integral floats and coerce them to `int`. Introduces implicit
     coercion nowhere else in the double and hides caller type bugs.
5. **Non-numeric values (`None`, `"5"`, `timedelta(seconds=1)`) and non-finite floats
   (`inf`, `-inf`, `nan`) (Stop 1).** Checking
   `isinstance(value, int) and not isinstance(value, bool)` before `>= 1` / `>= 0`
   short-circuits non-numbers and non-finite floats before any comparison.
   - **Option 5A (Recommended):** Cover non-numbers and `inf`/`-inf`/`nan` with the same
     check so all of them raise `ConfigRefused` (matching `valid_rank` and
     `test_publish.py:220`, closing the hole where `float("inf")` is admitted, and never
     leaking a bare `TypeError` on mixed bad configs).
   - **Option 5B:** Restrict the check to `float`/`bool` and let `None`, `"5"`, and
     `timedelta(seconds=1)` keep raising `TypeError`. Splits the error surface and breaks
     all-bounds reporting when combined with a zero count.
6. **The invariant checker (`double/pachinko_double/invariants.py:99-103, 228-255`) (Stop 1).**
   - **Option 6A (Recommended):** Have the five config invariants (`:228-255`) read the
     same whole-number bound predicate as `broken_bounds` (matching how the four rank
     invariants read `valid_rank`), and have `ExpiriesWithinLimit` (`:99-103`) skip its
     comparison when `s.config.max_consecutive_expiries` is not a whole number because
     `ExpiryLimitPositive` already reports that config (keeping `ExpiriesWithinLimit`'s
     behaviour unchanged for every whole-number limit, `0` and negatives included). Makes
     `double/pachinko_double/config.py:8-9`'s docstring true and ensures a hand-built
     `Snapshot` — both empty snapshots and a populated snapshot such as `BASE`
     (`double/tests/test_invariants.py:37-45`), built via `config(...)`
     (`double/tests/fixtures.py:39-41`) because `ConfigValues` takes all five arguments —
     with `config(max_pull_batch=1.5)` or `config(max_consecutive_expiries=None)` reports
     the broken invariant instead of passing or raising `TypeError`.
   - **Option 6B:** Leave `invariants.py` with bare `>=` comparisons and rewrite
     `config.py:8-9`'s docstring. Leaves `start.START` and `invariants.check` disagreeing
     on the same five bounds for hand-built snapshots.
7. **Scenario id in `docs/reference/testing.md` (Stop 1).**
   - **Option 7A (Recommended):** Take no scenario id. Keep the new tests in
     `double/tests/test_config.py` untagged, matching the rank precedent in
     `double/tests/test_publish.py:216-224`, because every catalog row requires a Rust
     owning test and this check is double-only.
   - **Option 7B (Fallback):** Register a new scenario row in `docs/reference/testing.md`
     and name its Rust owner. The next free id on `9fd59fc` is `S116` (`S115` is the
     highest row); if this fallback is chosen, re-read the highest id on the landing base
     because `T60` (`todo`) is in progress and may claim `S116` first.
