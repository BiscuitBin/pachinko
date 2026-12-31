# Checks that passed when they should not have

This report is for engineers and agents building and verifying the new `pachinko` queue. It answers
where our specification checker, scripts, and gates reported success without checking what we
thought, and what the Quint model cost and caught.

Whenever a check turns green, confirm three things. Make sure each command finished cleanly and a
deliberate break triggers the expected error. Also confirm any model reaches the state you meant to
check. Three terms recur below. A negative control is a deliberately broken input used to test a
check. A guard says when a model rule can run. The step bound limits the number of modelled actions
in a trace.

## Key findings

- **Confirm standalone checker limits beside the live gate.** Standalone Allium 3.6.1 hid an
  earlier `transitions` block behind a valid later block (**reproduced** 2026-12-30).
- **Check every shell producer before filtering its output.** Pipelines and `if` conditions hid
  failing commands as exit 0 or "no match" (**measured**, **reported**).
- **Require the named error in every negative control.** Checking only a nonzero exit or a
  self-derived list can credit the wrong failure (**measured**).
- **Five gate gaps remain visible on `main`.** Compatibility, effects, pre-commit, public
  interface, and agent checks still miss real changes (**measured**, **read in source**).
- **Never share a guard between a model and its check.** Four broken Quint models passed their
  original properties until separate checks caught each break (**measured**).
- **Quint became slow quickly, and no saved solver run found a fault that other checks had missed**
  (**reported**). [Decision 0037](../../../docs/decisions/0037-clean-slate.md) removed Quint; weigh
  these timings first.

## Limits of the evidence

Claims are marked **measured** (recorded probe), **reproduced** (re-run 2026-12-30), **read in
source** (verified on `main`), or **reported** (review record). Local Quint timings ran on one
arm64 Mac in November and December 2026, never on Linux, on code deleted in [decision
0037](../../../docs/decisions/0037-clean-slate.md). Continuous integration (CI) speed is in
[decision 0042](../../../docs/decisions/0042-plain-ci-jobs.md); [rebuild
learnings](../mvp-rebuild/learnings.md) is linked, not repeated.

## Allium 3.6.1 passed invalid specifications silently

Keep one `transitions` block per entity, check enum literals and guards by eye, and back guarantees
with tests. [Decision 0040](../../../docs/decisions/0040-alliumpy-as-the-allium-checker.md) pins
`alliumpy` (`==3.6.1.post1`), which wraps the same 3.6.1 binary. [`Justfile`](../../../Justfile)
passes `--fail-on info --fail-on-findings`, and
[`scripts/check_specs.py`](../../../scripts/check_specs.py) checks waivers and config names (**read
in source**).

In standalone Allium 3.6.1, a valid last `transitions` block hid an invalid earlier block
(**reproduced**, 2026-12-30). The entity below is wrong: records really move from `unsettled` to
`nacked`, but its first block says `acked -> nacked`. Standalone 3.6.1 reported nothing
(**measured**):

```allium
entity Record {
    status: queued | held
    mark: unsettled | acked | nacked
    -- Ignored by standalone Allium 3.6.1 because another transitions block follows:
    transitions mark { acked -> nacked }
    transitions status { queued -> held, held -> queued }
}
```

`Pocket`, `Record`, and `Lease` in [`pachinko.allium`](../../../docs/specs/pachinko.allium) each
declare one block today (**read in source**). The 2026-12-30 check used standalone 3.6.1 and did
not exercise `alliumpy gate`.

### Historical checker probes and current limits

| Limit | Minimal example | Evidence and live status |
| --- | --- | --- |
| Only the last `transitions` block is checked | Invalid `transitions mark` before `transitions status` | **Reproduced** on standalone 3.6.1 (2026-12-30); live entities have one block |
| A `when` clause without a `transitions` block | `nacked_at: Timestamp when mark = nacked` | Passed standalone `check` (**measured**); live field uses `when status = held` |
| An unvalidated enum literal in an emission | `outcome: PublishOutcome.nonsense` | Historical probe ([pull request 77](https://github.com/BiscuitBin/pachinko/pull/77), **measured**) |
| Contradictory guard bounds | `requires: size > 5 and size < 2` | Current limit in [Work with the specifications](../../../docs/how-to/work-with-the-specs.md) |
| A `.created(...)` call bound or nested | `let r = Record.created(...)` or nested in a field | Hook ([decision 0039](../../../docs/decisions/0039-rules-live-in-checks.md)) catches `let`; nested form can misreport status |
| Prose guarantees and helper functions | `@guarantee` prose or `valid_rank(...)` | Covered by manual tests ([Testing](../../../docs/reference/testing.md), **read in source**) |

Treat `allium plan` output as suggestions, because clause order changes it (**measured**,
[pull request 77](https://github.com/BiscuitBin/pachinko/pull/77)).

## Shell checks that can hide command failures

Capture each command's output and confirm exit 0 before filtering or testing it. With `pipefail`
off, a pipeline returns its last exit status; even with `pipefail` on, a condition can mistake an
error for an ordinary result.

| Unsafe form and how it misleads | Safer form |
| --- | --- |
| `git diff "$base" -- f \| rg -n 'pat'` (**observed**): expecting exit 1 masks `git` exit 128; `! rg` flips error exit 2 to 0 | Check `git diff` exit 0 first. For absence: `if rg -n 'pat' "$in"; then exit 1; else [ "$?" -eq 1 ] \|\| exit 1; fi` |
| `test -z "$(git status --short)"` (**reproduced**): a failing `git` prints nothing, so `test -z` exits 0 | Run `out=$(git status --short) \|\| exit 1`, then `[ -z "$out" ] \|\| exit 1` |
| `if just --summary \| tr ' ' '\n' \| grep -qx 'verify-quint'; then` (**review scenario**): `if` takes the false branch on error | Run `r=$(just --summary) \|\| exit 1`, require `check-quint` as a whole token, then check `verify-quint` |
| `find dir \| LC_ALL=C sort \| shasum -a 256` (**observed**): `shasum` exits 0 on a `chmod 000` folder | Walk and hash in Python with an `os.walk` `onerror` callback that raises; require exit 0 |
| `cmd \| tail` (**observed**: hid missing coverage tool) or `cmd \| grep -cE 'Passed'` (**simulated**: hid failing hook) | Capture output and require exit 0 before filtering or comparing |

Positive controls for text searches need real targets too. A single-line search matched a made-up
one-line control while missing a real sentence wrapped across two lines (**measured**). Always use
a known match from the files you actually search.

## Negative controls failed for the wrong reason

A negative control proves a check bites only when it triggers the intended error (**measured**
unless noted):

- **Require the named error, not just a nonzero exit.** An effects harness credited any compiler
  error, though its saved runs hit the named diagnostics. Twice in
  [pull request 65](https://github.com/BiscuitBin/pachinko/pull/65), Apalache failed to bind its
  port, blaming the mutant once and the pass once.
- **Never derive expected lists from the thing under test.** Early `check-effects.sh` read bans
  only from `crates/libpachinko/clippy.toml`, so deleting a ban shrank both lists.
  [`scripts/check-effects.sh`](../../../scripts/check-effects.sh) now cross-checks `clippy.toml`
  against fixture tags (**read in source**).
- **Check that the restored-state check sees the files.** `git status` missed ignored probe copies
  because Git ignores that folder. A direct file comparison was needed to confirm restoration.

## Gate blind spots still visible on `main`

Read each gate's source before trusting a green run. Several older gaps are already closed and are
left out here.

| Gate on `main` | Gap visible today | Evidence and version |
| --- | --- | --- |
| `just semver` | Advisory check; misses changed method return types | **Measured** on `cargo-semver-checks` 0.51.0 (missed trait return and `Queue::lease_view` in [pull request 79](https://github.com/BiscuitBin/pachinko/pull/79)) |
| `just effects` | Host Clippy skips other targets and mixed feature combinations | **Read in source** ([`check-effects.sh`](../../../scripts/check-effects.sh), [decision 0008](../../../docs/decisions/0008-std-library.md)); crate denylist covers all targets |
| `just lint` | Large-file hook omits `--enforce-all`, so untracked large files can pass | **Read in source** at the pinned `prek` 0.6.2: without the flag, the [hook](https://github.com/j178/prek/blob/v0.6.2/crates/prek/src/hooks/check_added_large_files.rs) checks only files staged as new. **Measured** on 0.5.7 and 0.6.1 (1 MiB plus 1 byte passed), not on 0.6.2 |
| [`check_public_api.py`](../../../scripts/check_public_api.py) | Doc-example scanner accepts `assert!` inside a string literal | **Read in source** ([decision 0039](../../../docs/decisions/0039-rules-live-in-checks.md)); generic bounds and constant exemptions are deliberate |
| [`check_agents.py`](../../../scripts/check_agents.py) | Skips gitignored, untracked `.claude/CLAUDE.md` files | **Read in source** ([`.gitignore`](../../../.gitignore) hides `.claude/*` except `settings.json` and `skills/`) |

## One shared guard let broken Quint models pass

Never reuse a model's guard inside its check, and verify reachability separately. Four broken Quint
models passed their original checks, and separate checks caught each break (**measured**, arm64
Mac, Quint 0.34.0, Apalache 0.62.4).

![Flow diagram of a broken release guard in the Quint model: sharing the guard between the model action and FiredMatchesGuards let all 40 checks pass at 5 steps, whereas an independent check reading pre-release state directly failed at state 5.](guard-circularity.svg)

| What was broken | Checks still passed | What caught it |
| --- | --- | --- |
| Dropped active-lease check in no-pocket guard ([pull request 60](https://github.com/BiscuitBin/pachinko/pull/60)) | All 12 properties passed at 8 steps (89.5 s) | Separate scratch check failed at 4 steps |
| Hold-record guard refused pocket `"a"` ([pull request 65](https://github.com/BiscuitBin/pachinko/pull/65)) | All 40 properties passed at 5 steps | Nonempty-reply check for `HoldRecord` failed at state 4 |
| Release guard refused `"a"` and update corrupted held records ([pull request 65](https://github.com/BiscuitBin/pachinko/pull/65)) | All 40 properties passed at 5 steps (68 s) | Independent pre-release check failed at state 5 |
| Added `limit >= 1` to lease-holder pull guard ([pull request 65](https://github.com/BiscuitBin/pachinko/pull/65)) | All 40 properties passed at 5 steps (70 s) | Strengthened `LeaseHolderPullsWithinLease` failed at state 5 |

Verify reachability separately so a shallow bound or silent skip cannot hide a bug (**measured**).
First, the three-rule recipe stayed green when its step bound fell from eight to three. Second, a
false `assume` left the start state intact until an explicit property caught it at state 0. Third,
hiding a pocket from a shared helper passed all 40 checks at four steps until a check read prior
pocket state directly.

## What the Quint model cost and caught

Weigh solver cost against reach before bringing Quint back; [decision
0037](../../../docs/decisions/0037-clean-slate.md) removed Quint while keeping that option open.

Writing the nine-rule model ([pull request 61](https://github.com/BiscuitBin/pachinko/pull/61))
exposed that the old specification omitted unjoined callers ([decision
0022](../../../docs/decisions/0022-quint-model-of-the-queue.md)). However, [rebuild
learnings](../mvp-rebuild/learnings.md) found no saved solver run exposing a specification or Rust
fault (**reported**). Counting actions put two simultaneous leases at seven steps and a release
beside another lease at eight (**measured**).

Apalache slowed at higher step bounds on one arm64 Mac (Quint 0.34.0, Apalache 0.62.4, November and
December 2026), varying across models and starting states (**measured**).

![Logarithmic chart of local arm64 Mac Apalache property-pass wall times versus step bound across four Quint models: 3-rule model started with three consumers and two pockets, 9-rule publish draft, 12-rule pull draft, and 10-rule model without joins whose 6-step run was stopped after 90 minutes with no result.](quint-depth-scaling.svg)

A full local run grew from about 140 s on the smallest model to 2,668 s on the last (**measured**).
The last model's step bound was cut to five after a six-step pass was stopped at 90 minutes
([pull request 79](https://github.com/BiscuitBin/pachinko/pull/79)). Because the models differ in
more than one way, these times do not isolate one cause. [Decision
0031](../../../docs/decisions/0031-quint-cost-cut-and-ceiling.md) split the work into groups
balanced by measured cost.

Three rewrites had comparable before-and-after timings (**measured**):

![Horizontal bar chart starting at zero seconds comparing three paired Quint rewrites on one arm64 Mac: atBack from 66 s to 12 s, FiredMatchesGuards from 70 s to 22 s, and PublishAnsweredByOneRule from 37 s to 17 s.](quint-speedups.svg)

Small local rewrites and solver options gave no clear gain on single runs (**measured**). An
array-based solver encoding failed at the start state. Probes with smaller instance domains were
stopped before they finished.

## Plain-language rewrites dropped technical caveats

Audit compressed summaries line by line against their primary source; path checks prove only that
cited lines exist, not that they support the text.

The 2026-12-29 [Apache Iggy review](../apache-iggy/README.md) checked about 545 claims and recorded
103 findings, including missing details (**reported**). A second pass recorded 61 findings, mostly
in new summaries, and the final edits had no third independent check.

A cold review of the rewritten handbook pages reported 8 false statements, 4 lost facts, 3
contradictions, and 7 misreadings (**reported**). For example, writing "lapses in a row" dropped
the rule that an ack or nack resets parking. One attempted fix still misstated shutdown exit
status; [HTTP API](../../../docs/reference/http-api.md) exits 0 on a clean stop and non-zero on an
abort (**read in source**).
