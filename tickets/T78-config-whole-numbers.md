---
id: T78
title: "Refuse non-whole-number config values in the Python double"
status: done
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
says `main`, but `double/` and T47 exist only on `quint-spec`, so basing on and landing
in `quint-spec` is the exception to §11 that T48 and T67 also use. The pull request from
branch `mk-t78-config-whole-numbers` lands this ticket file on `quint-spec`, and an agent
picks it up only after that has merged. T47 is already merged on `quint-spec`, which is
why `depends_on` stays empty (`[]`).

On 2026-12-15 the maintainer ruled on every design point (listed under Open points),
leaving no design choice for the executing agent.

### What exists today

Every path, line number and measurement below was checked against `origin/quint-spec`
head `9fd59fc`.

- **Double config, start path and checker.**
  - `double/pachinko_double/config.py:27-36` defines
    `broken_bounds(values: _ConfigBounds) -> tuple[str, ...]`, which checks the five
    bounds in declared order (`ExpiryLimitPositive`, `PullBatchPositive`,
    `LeaseTtlNonNegative`, `SupersededTtlNonNegative`, `DeadLetterTtlNonNegative`) using
    bare `>= 1` and `>= 0` comparisons with no type check.
  - `Config.__post_init__` (`double/pachinko_double/config.py:47-50`) raises
    `ConfigRefused(broken)` (`double/pachinko_double/refusals.py:16-24`, which stores
    `invariants: tuple[str, ...]` and formats `f"the config breaks {', '.join(invariants)}"`).
  - `start.START` (`double/pachinko_double/start.py:24, 72-79, 87-93`) calls
    `broken_bounds(view.config)` in `_start_deployment_guard` and `_start_refusal`
    (passing only `broken` to `ConfigRefused`); `Queue.__init__`
    (`double/pachinko_double/queue.py:260-263`) dispatches `start.START`.
  - `ConfigValues` (`double/pachinko_double/inspection.py:42-58`) accepts any value so
    hand-built snapshots and `start.START` tests can pass invalid configs.
  - `StartRuleTest` (`double/tests/test_coverage.py:234-247`) calls
    `broken_bounds(config(**{field.name: -1 ...}))`, asserts `len(broken) == 5`, and
    matches each returned name against `invariant <name>` and `StartDeployment`'s
    `requires:` lines in `docs/specs/pachinko.allium`.
  - `double/pachinko_double/invariants.py:228-255` compares `s.config.<field> >= 1` or
    `>= 0` directly rather than sharing `broken_bounds`, even though
    `double/pachinko_double/config.py:8-9` says "the invariant checker reads the same
    five bounds from every snapshot". Earlier in `REGISTRY`, `ExpiriesWithinLimit`
    (`double/pachinko_double/invariants.py:99-103`) compares
    `p.consecutive_expiries <= s.config.max_consecutive_expiries`, so on a populated
    snapshot such as `BASE` (`double/tests/test_invariants.py:37-45`) with
    `max_consecutive_expiries=None` or `"5"`, it raises `TypeError` before
    `ExpiryLimitPositive` can report. By contrast, the four rank invariants
    (`double/pachinko_double/invariants.py:109-122, 181-199`) call `valid_rank`.
  - `double/pachinko_double/pull.py:88-92, 105-107` computes the batch with
    `oldest(queued, min(limit, view.config.max_pull_batch))`, slicing `[:n]`.
- **Measured behaviour at `9fd59fc`.** Measured on Python 3.14.10 via the probe below.
  `Config(...)`, identical across all five fields unless noted:

  | Value | Result today |
  | --- | --- |
  | `1.5`, `2.0`, `True`, `float("inf")` | admitted on all five fields |
  | `0.5`, `False` | admitted on the three TTLs; `ConfigRefused` naming the field's bound on the two counts |
  | `float("nan")`, `float("-inf")`, `-0.5` | `ConfigRefused` naming the field's bound on all five fields |
  | `None`, `"5"`, `timedelta(seconds=1)` | bare `TypeError` from `>=` in `broken_bounds`, not a refusal |

  With three records queued in one pocket, `Queue.pull("c1", limit)` against a
  `max_pull_batch` cap:

  | `max_pull_batch` | `limit = 1` | `limit = 2` | `limit = 10` |
  | --- | --- | --- | --- |
  | `1.5` | batch of 1 | `TypeError: slice indices must be integers …` | same `TypeError` |
  | `2.0` | batch of 1 | batch of 2 (`min(2, 2.0)` returns `int` `2`) | same `TypeError` |
  | `True` | batch of 1 | batch of 1 (cap read as `1`) | batch of 1 (cap read as `1`) |

  T47 B1's "a later pull fails" occurs only when `max_pull_batch < limit` so `min`
  returns the cap. An integral float such as `2.0` crashes `oldest` (`pull.py:92`) as
  soon as the cap binds.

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
  (`double/tests/test_publish.py:216-224`) refuses `1.5`, `5.0`, `"5"` and `None` as
  `RankOutOfRange` with no `# scenario:` tag (`TestDefRunTest`,
  `double/tests/test_coverage.py:261-274`, still enforces that it runs and passes).
- **Design as ruled (2026-12-15).**
  - **One predicate.** Add one whole-number predicate (such as
    `is_whole_int(value: object) -> bool`, returning
    `isinstance(value, int) and not isinstance(value, bool)`) in
    `double/pachinko_double/model.py` beside `valid_rank`; do not change `valid_rank`.
    `broken_bounds`, the invariant checker and the refusal message helper all call it.
  - **Bounds and `StartRuleTest`.** `broken_bounds` (`double/pachinko_double/config.py:27-36`)
    checks the predicate before `>= 1` / `>= 0` on all five fields (counts by Allium's
    `Integer`, TTLs by N01; refusing `bool`, integral floats such as `2.0`, fractions,
    `inf`/`-inf`/`nan` and non-numbers with no conversion). `broken_bounds` keeps
    returning only the tuple of broken invariant names in declared order, so
    `StartRuleTest` is untouched. `ConfigValues` remains permissive.
  - **Refusal shape and shared helper (R1).** `ConfigRefused`
    (`double/pachinko_double/refusals.py:16-24`) keeps `invariants` as its only public
    attribute (no new public attribute). When every value is a whole number, its message
    stays exact (`the config breaks PullBatchPositive`). When one or more fields hold a
    non-whole value, it appends each non-whole field and its `repr` in declared bound
    order (`max_consecutive_expiries`, `max_pull_batch`, `lease_ttl`, `superseded_ttl`,
    `dead_letter_ttl`), separated by a semicolon and a space:
    - one non-whole field:
      `the config breaks PullBatchPositive (max_pull_batch is 1.5, not a whole number)`
    - several non-whole fields:
      `the config breaks ExpiryLimitPositive, PullBatchPositive, DeadLetterTtlNonNegative (max_pull_batch is None, not a whole number; dead_letter_ttl is 0.5, not a whole number)`
    - `Config.__post_init__` (`config.py:47-50`) and `start._start_refusal`
      (`start.py:87-93`) build `ConfigRefused` through one shared helper in `config.py`,
      so the two messages cannot differ.
  - **Invariant checker (R4).** The five config invariants
    (`double/pachinko_double/invariants.py:228-255`) use the `model.py` predicate before
    `>= 1` / `>= 0` (formatting non-whole values with `!r`). `ExpiriesWithinLimit`
    (`:99-103`) skips its comparison when `s.config.max_consecutive_expiries` is not a
    whole number because `ExpiryLimitPositive` already reports that config, while keeping
    its behaviour unchanged for every whole-number limit (`0` and negatives included).
- **Specification, Quint, Rust and catalog need no change.**
  - **Specification (`docs/specs/pachinko.allium:359-365, 393-408, 1338-1373, 1523-1538`):**
    `config` already types counts as `Integer` and TTLs as `Duration` (resolution left to
    implementations, N01); `StartDeployment` and `StartRefusals` already specify the five
    bounds and `ConfigRefused`.
  - **Quint (`quint/pachinko.qnt:59-61, 289-296, 830-831`):** models only
    `const max_pull_batch: int` (no floats, booleans cannot inhabit `int`).
  - **Rust (`crates/libpachinko/src/config.rs:73-86, 124-129, 312-345`;
    `crates/pachinko/src/config.rs:287-316, 339-424`):** `libpachinko::Config` uses `u32`
    counts and `std::time::Duration` TTLs (sub-millisecond durations allowed per N01);
    the service CLI parses spec flags with `i128::from_str` (`signed_millis` `:392-405`,
    `signed_count` `:411-424`, `is_negative_integer` `:382-386`) so well-formed negatives
    reach `ConfigRefused` and non-integers return `ServeError::Usage` (T47 Q2 at
    `tickets/T47-start-rule-and-config-bounds.md:1074-1076`, and
    `docs/reference/configuration.md:19-36`, "Service flags").
  - **Catalog (`docs/reference/testing.md:198-321`):** 113 scenarios (`S001` to `S115`,
    `S009`/`S010` retired; `S116` next free at `9fd59fc`); each row needs a Rust owner,
    so this double-only check takes no scenario id (`double/tests/test_publish.py:216-224`).
- **Gate placement.** `just python-double` (`Justfile:688-690`) runs outside `just check`
  and CI (`double/README.md:14`, T47 B2 at `tickets/T47-start-rule-and-config-bounds.md:1786`),
  so this ticket runs it by name.

## Goal

Enforce whole numbers (`int`, not `bool`, no conversion) on all five configuration fields
in `Config`, `start.START` and `invariants.check` per the 2026-12-15 design in Context,
with tests across all five fields and updated double notes.

## Non-goals

- No change to `docs/specs/pachinko.allium`, `quint/`, `crates/`, `docs/reference/testing.md`
  or any handbook page under `docs/`.
- No change to `valid_rank` in `double/pachinko_double/model.py`, no new public attribute
  on `ConfigRefused`, and no validation on `ConfigValues`.
- No change to `just check` or CI to add `just python-double`.
- No new config fields, defaults, or bounds beyond enforcing whole numbers on the five
  existing fields.

## Files touched

| Path | Class | Change |
| --- | --- | --- |
| `double/pachinko_double/model.py` | shared, own lines | Add one whole-number predicate beside `valid_rank`; leave `valid_rank` unchanged |
| `double/pachinko_double/refusals.py` | shared, own lines | Keep `invariants` as the only public attribute on `ConfigRefused`; format non-whole field details while leaving all-whole-number messages unchanged |
| `double/pachinko_double/config.py` | shared, own lines | Use the `model.py` predicate in `broken_bounds` (names only); add one shared refusal helper for `Config.__post_init__` and `start._start_refusal`; update module docstring |
| `double/pachinko_double/start.py` | shared, own lines | `_start_refusal` (`:87-93`) calls `config.py`'s shared refusal helper |
| `double/pachinko_double/invariants.py` | shared, own lines | Five config invariants (`:228-255`) use the `model.py` predicate; `ExpiriesWithinLimit` (`:99-103`) skips non-whole limits |
| `double/tests/test_config.py` | shared, own lines | Red, then green tests across all five fields, exact R1 messages from both `Config` and `start.START`, mixed configs, and boundary `int` values |
| `double/tests/test_invariants.py` | shared, own lines | Empty and populated (`BASE`) snapshot controls built with `config(...)` for non-whole config values and `ExpiriesWithinLimit` on whole-number limits |
| `double/SPEC-NOTES.md` | shared, own lines | Update N09 (2026-12-15 ruling, extra message detail per line 129, spec unchanged), N01, and the dated rulings table |
| `double/README.md` | shared, own lines | Update config/start (`:422-425`) and clock/duration (`:454-456`) notes |
| `tickets/README.md` | shared, own lines | T78's `Status` cell |
| `tickets/T78-config-whole-numbers.md` | ticket | `status:` and hand-back notes |

## Steps

Adversarial review follows `CONVENTIONS.md` §14. Because every design choice is ruled
before this ticket starts, the one closing checkpoint T78-1 is enough. `double/**` and
`tickets/**` are exempt from CI's Quint verification on `pull_request` runs only
(`scripts/quint-exempt-paths.txt:30, 34`; `scripts/ci_quint_exempt.py` answers `true` for
every other event), so this ticket runs no `just verify-quint`.

0. **Worktree and baseline (`plan-change` skill).** Run `git fetch origin` (network,
   authorised by this step), confirm `tickets/T78-config-whole-numbers.md` exists on
   `origin/quint-spec`, create branch `ticket/t78-config-whole-numbers` and its worktree
   from `origin/quint-spec`, and run `just initialize` (network, authorised by this step).
   Run `just check` and `just python-double` on the untouched worktree and quote both as
   the baseline. Re-read Context against the landing base. **Stop:** if
   `tickets/T78-config-whole-numbers.md` is missing from `origin/quint-spec`, if either
   baseline command is red, or if any Context fact has moved.
1. **Red tests first, then the fix (no skill in `.agents/skills/` covers Python under
   `double/`; `rust-change` is for `crates/`).**
   - Add tests in `double/tests/test_config.py` and `double/tests/test_invariants.py`:
     - All five fields refusing fractions (`1.5`, `0.5`, `-0.5`), integral floats (`2.0`,
       `0.0`), `bool` (`True`, `False`), non-finite floats (`inf`, `-inf`, `nan`) and
       non-numbers (`None`, `"5"`, `timedelta(seconds=1)`), with boundary `int` values
       (`1` for counts, `0` for TTLs) still admitted.
     - Exact `ConfigRefused` message text from both `Config(...)` and direct
       `dispatch(start.START, ...)` on `config(...)` (with `outcome.created is None`)
       for: one fraction (`max_pull_batch=1.5`), a string value (`superseded_ttl="5"` ->
       `the config breaks SupersededTtlNonNegative (superseded_ttl is '5', not a whole number)`,
       proving `repr` rather than `str`), two bad fields in declared order (for example
       `max_pull_batch=1.5` and `lease_ttl=True`), the three-field mixed config that no
       short-circuit can pass (`max_consecutive_expiries=0`, `max_pull_batch=None`,
       `dead_letter_ttl=0.5`, naming
       `("ExpiryLimitPositive", "PullBatchPositive", "DeadLetterTtlNonNegative")` and
       both non-whole fields in declared order), and a whole-number broken config
       (`max_pull_batch=0`, unchanged text `the config breaks PullBatchPositive`). Each
       of the five fields must appear by name in the detail part of at least one tested
       message.
     - Invariant controls on empty snapshots and on a populated snapshot such as `BASE`
       (`double/tests/test_invariants.py:37-45`) built with `config(...)`
       (`double/tests/fixtures.py:39-41`), including `max_consecutive_expiries=None` and
       `"5"` on `BASE` without raising `TypeError`, `max_consecutive_expiries=1.5` on
       `BASE` reporting exactly `ExpiryLimitPositive` and nothing else (proving the guard
       does not merely catch `TypeError`, since `BASE` holds a parked pocket with 3
       expiries), and `ExpiriesWithinLimit` continuing to fire for whole-number limits
       (`0` and negatives included).
     - Run `just python-double` on the unpatched tree as the **positive control** and
       quote its non-zero failure output in Hand-back notes.
   - Implement the design in `model.py`, `refusals.py`, `config.py`, `start.py` and
     `invariants.py`, then re-run `just python-double` and confirm all tests pass.
   - **Stop:** if the repair needs an edit outside `Files touched` (`CONVENTIONS.md` §11),
     not when a failing test merely sits in another file.
2. **Notes and docstrings (`review-change` skill).** Update `double/SPEC-NOTES.md` (N09
   recording the 2026-12-15 ruling, noting that the message says more than
   `StartRefusals` lists and that the field and value are identifying arguments under
   T52's rule at `double/SPEC-NOTES.md:129`, with the specification unchanged; N01 noting
   whole-millisecond enforcement on `Config` and `start.START`; a `2026-12-15` row in the
   dated rulings table at `:104-129`), `double/README.md` (`:422-425`, `:454-456`), and
   touched docstrings (`config.py:3-9`, `refusals.py:16-20`, `start.py:14-16`). Use
   `review-change` over the full diff, then run `just python-double` (checks
   `double/README.md` doctests too) and `just check-docs`. **Stop:** if a repair needs
   an edit outside `Files touched`.
3. **Close (`project-check` skill; `fix-quality` if a gate fails).** Run
   `git fetch origin` (network, authorised by this step) and rebase onto or merge
   `origin/quint-spec` (`CONVENTIONS.md` §11).

   **Adversarial review** (`CONVENTIONS.md` §14), checkpoint T78-1, before the closing
   commit: over the whole diff against `origin/quint-spec`, both lenses (`conformance`
   and `breakage`). At `estimated_size: S`, triage may be inline by the executing agent,
   except that any finding the executing agent would mark invalid must go to a separate
   triage subagent (neither reviewer nor executing agent). Apply valid fixes within
   `Files touched`, hand back any out-of-scope finding, and record the review in
   Hand-back notes.

   Because quoting a run inside this ticket changes the commit SHA, close in two commits:
   run the whole Verification block below on a clean `HEAD` after the closing merge or
   rebase and after the review fixes, and quote its output in Hand-back notes headed by
   that SHA; then set `status: done` in `tickets/T78-config-whole-numbers.md` and
   `tickets/README.md`, commit the notes and status update, and rerun `just check` and
   `git status --short` on that notes commit, reporting that run to the maintainer rather
   than editing the ticket again.

   **Authorisation required (Stop):** pushing the branch and opening the pull request are
   each separately authorised (`AGENTS.md`, `CONVENTIONS.md` §11). Stop and ask for each
   by name before running it.

## Acceptance criteria

- Positive control: Hand-back notes quote `just python-double` failing on the new tests
  before the fix is applied.
- One whole-number predicate sits in `double/pachinko_double/model.py` beside
  `valid_rank` (`valid_rank` unchanged), shared by `broken_bounds`, the invariant checker
  and the refusal helper; `broken_bounds` returns bound names only; `ConfigRefused` keeps
  `invariants` as its only public attribute; `Config.__post_init__` and
  `start._start_refusal` share one refusal helper.
- Tests cover all five fields for fractions, integral floats, `bool`, `inf`/`-inf`/`nan`
  and non-numbers, boundary `int` values admitted, and exact `ConfigRefused` message text
  from both `Config` and `start.START` (with `outcome.created is None`) for one fraction,
  `superseded_ttl="5"` (`the config breaks SupersededTtlNonNegative (superseded_ttl is '5', not a whole number)`),
  two bad fields, the `0` / `None` / `0.5` three-field mix, and a whole-number broken
  config (`max_pull_batch=0`, unchanged text), with each of the five fields appearing by
  name in the detail part of at least one tested message.
- `invariants.check` catches non-whole config values on both empty snapshots and `BASE`
  (built with `config(...)`) without raising `TypeError`, reports exactly
  `ExpiryLimitPositive` and nothing else on `BASE` with `max_consecutive_expiries=1.5`,
  and keeps `ExpiriesWithinLimit`'s behaviour for every whole-number limit (`0` and
  negatives included).
- `StartRuleTest`, `TestDefRunTest` and `test_interface.py` pass unchanged, and
  `just python-double` passes.
- `double/SPEC-NOTES.md` (N09 citing line 129, N01, dated table), `double/README.md` and
  touched docstrings match the landed behaviour.
- Checkpoint T78-1 ran per `CONVENTIONS.md` §14 (inline triage at size S, rejections sent
  to a separate subagent) and every valid in-scope finding is fixed.
- Hand-back notes quote the whole Verification block headed by a clean `HEAD` after the
  closing merge or rebase and after the review fixes; on the closing notes commit,
  `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` is empty, reported to the maintainer.

## Verification

Before applying the fix (Step 1 positive control), run `just python-double` with only the
new tests added and confirm it exits non-zero with the new tests failing; quote that
output in Hand-back notes.

Run the whole block below on a clean `HEAD` after the closing merge or rebase and after
the review fixes, and quote its full output in Hand-back notes headed by
`git rev-parse --short HEAD`. Under `set -euo pipefail`, any failing check exits non-zero
immediately without masking its status (T47 B3), and `just python-double` runs by name
because neither `just check` nor CI runs it (T47 B2). After committing Hand-back notes
and `status: done`, rerun `just check` and `git status --short` on that notes commit and
report the output to the maintainer rather than editing the ticket again:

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

Built by Claude Code (`claude-opus-5-5`) on 2026-12-15. The change is `fe802a2`, the
review's fixes are `ac88341`. `origin/quint-spec` was at `8d88f5c`, already merged into the
branch at `b3b385a`, and had not moved when fetched before the closing run, so there was
nothing to merge.

**An exception to Step 0, ruled by the maintainer on 2026-12-15 ("Use this branch").** The
pull request with this ticket was still open, so the ticket file was not on
`origin/quint-spec` and Step 0 stopped. The work was done on `mk-t78-config-whole-numbers`,
in its worktree, in place of the branch `branch:` names, so the ticket and its
implementation land together.

### What was built

- `is_whole_int` in `double/pachinko_double/model.py`, the one predicate. `broken_bounds`,
  the refusal helper and the checker call it; `valid_rank` is unchanged.
- `config_refusal` in `double/pachinko_double/config.py`, the one helper `Config` and
  `start._start_refusal` build `ConfigRefused` through.
- `value_text` in `double/pachinko_double/model.py`, which the review added. It gives a
  value's `repr`, or `<unprintable Fraction>` (its type's name) when `repr` raises.

### For the maintainer

- **Wording no ruling covers:** `<unprintable TypeName>`. R1 says a value is shown by its
  `repr`, and some values have none: `repr(Fraction(10**4300, 3))` raises `ValueError`,
  which came out in place of `ConfigRefused`.
- **Handed back, not fixed:** `Queue.publish` with the rank `Fraction(10**4300, 3)` raises
  `ValueError`, not `RankOutOfRange`, because `rank_text` calls `repr` unguarded. It
  predates this ticket.
- **Not a defect, by the ticket's design:** dispatching the Pull table on a hand-built
  `ConfigValues` still trusts its values. `Queue` takes a `Config`, which is checked.

### Baseline (step 0)

At `b3b385a`, the untouched worktree, with `~/.cargo/bin` first on `PATH`. Without that,
`just check` stops at `check-toolchain` here, because pixi's cargo comes first; every run
below used it.

```text
$ just check; echo "exit $?"
All checks passed and the worktree is unchanged.
exit 0
$ just python-double; echo "exit $?"
Ran 329 tests in 0.289s
OK
exit 0
```

No Context fact had moved: `git diff --stat 9fd59fc HEAD` is empty over `double/`,
`docs/specs/`, `quint/`, `docs/reference/testing.md`, the `Justfile` and the two Rust config
files.

### Positive control (step 1)

At `b3b385a` with uncommitted changes, the new tests over the unpatched code. The same
failures under other fields and values are elided:

```text
$ just python-double; echo "exit $?"
ERROR: test_a_string_is_named_by_its_repr
ERROR: test_a_whole_number_out_of_bounds_is_named_by_its_bound_alone_beside_two_that_are_not_whole
ERROR: test_an_expiry_limit_no_int_compares_with_is_named_without_a_type_error
ERROR: test_each_value_is_named_once_on_an_empty_and_a_populated_snapshot
ERROR: test_every_field_refuses_every_value_that_is_not_a_whole_number
FAIL: test_a_fraction_is_named_with_its_field
FAIL: test_a_fractional_expiry_limit_is_not_compared_with_a_pockets_expiries
FAIL: test_each_value_is_named_once_on_an_empty_and_a_populated_snapshot
FAIL: test_every_field_refuses_every_value_that_is_not_a_whole_number
FAIL: test_every_test_def_was_collected_and_outside_this_module_passed
FAIL: test_two_values_are_named_in_declared_order
Ran 340 tests in 0.262s
FAILED (failures=118, errors=49)
error: recipe `python-double` failed on line 690 with exit code 1
exit 1
```

Three new tests pass on both sides, because they hold what must not change: the boundary
ints, the message of a whole-number broken config, and `ExpiriesWithinLimit` on whole-number
limits. The review's own cases failed the same way at `fe802a2` with uncommitted changes
(`failures=2, errors=31`) before `value_text` was added.

### Adversarial review T78-1

Two lenses, conformance and breakage, by Codex Sol (`codex exec -m gpt-6.2-sol -s
read-only`) over `b3b385a...fe802a2`. The executing agent triaged inline; the two findings it
would have rejected went to a separate subagent, which upheld one. The verdicts are in
`ai_tmp/review/T78-1/verdicts.md`. No finding was high, so there was one round, and the fixes
themselves had no second review.

| Finding | Severity | Verdict |
| --- | --- | --- |
| A value whose `repr` raises prevents the refusal and the checker's report (both lenses) | medium | Valid (separate subagent), `value_text` added |
| The checker's witness for an `int` subclass changed from `0` to its `repr` (both lenses) | low | Valid, whole numbers stay in decimal |
| An object that impersonates `int`, such as `Mock(spec=int)`, passes the predicate | medium | Invalid (separate subagent): it is the predicate the ticket rules, the base behaves the same, and a stricter type check would not close it |
| A compare-first mutant passed the tests | medium | Valid, `Decimal("sNaN")` added and a comment corrected |
| A predicate that admits `Fraction(2, 1)` passed the tests | medium | Valid, case added |
| Order, completeness and the old comma wording were not pinned | low | Valid, two messages added |
| One bad field could hide another in the checker | low | Valid, test added |
| Ints past 64 bits and `int` subclasses were not pinned as admitted | low | Valid, test added |
| `vars()` misses a public attribute held in a slot | low | Valid, read by `dir` |
| A second start with a broken config was not pinned as a `Defect` | low | Valid, cases added |

After the fixes, 13 mutants built from these findings and the design each failed the suite,
and the unmodified copy passed. A separate `code-review` pass over `fe802a2` had no
important findings.

### Verification block

At `ac88341`, a clean worktree, after the review fixes. The recipes' own command lines, the
row of test dots and the output of `just check` before its last recipe are
elided:

```text
$ git rev-parse --short HEAD
ac88341
python-double: Python 3.14.10
Ran 344 tests in 0.202s
OK
python-double: exit 0
markdownlint.............................................................Passed
typos....................................................................Passed
lychee...................................................................Passed
Validated 58 pages and 59 canonical topics.
compared 13 SVGs under docs/ with scripts/diagrams.py
check-docs: exit 0
[... just check's recipes elided ...]
==> just check-clean
The worktree matches the check baseline.
All checks passed and the worktree is unchanged.
check: exit 0
git status --short: empty, exit 0
```

## Open points

All design points were ruled by the maintainer on 2026-12-15; nothing stays open for the
executing agent:

- **R1 — Refusal shape (ruled 2026-12-15): "Name the bound and the value".** Non-whole
  values (including `None`, `"5"`, `timedelta`, `inf`, `-inf` and `nan`) raise
  `ConfigRefused` with `invariants` holding only the broken bound names in declared order
  and the message also naming each non-whole field and its `repr`, so callers see which
  value failed without adding a public attribute or changing all-whole-number messages.
- **R2 — TTLs (ruled 2026-12-15): "Refuse them too".** All three TTLs require whole
  milliseconds, justified by spec note N01's exact `int` millisecond arithmetic.
- **R3 — `bool` and integral floats (ruled 2026-12-15): "Refuse both".** Both `bool` and
  integral floats such as `2.0` are refused on every field with no conversion, matching
  `Integer`/N01 and preventing slice `TypeError` when a float cap binds.
- **R4 — Invariant checker (ruled 2026-12-15): "Apply the same rule".** The five config
  invariants share the whole-number predicate and `ExpiriesWithinLimit` skips non-whole
  limits so `invariants.check` agrees with `start.START` and never crashes on populated
  hand-built snapshots.
- **Scenario id (ticket's own choice, not a maintainer ruling; noted in summary with no
  objection):** `S116` is the next free catalog id at `9fd59fc`, and this ticket takes
  none because every catalog row requires a Rust owning test and this check is
  double-only.
