---
id: T91
title: "Decide where effect traits live for record-queue and libpachinko"
status: done
depends_on: []
parallel_with: []
branch: ticket/t91-record-queue-effect-traits
estimated_size: S
---

# T91: Decide where effect traits live for record-queue and libpachinko

## Context

Decision 0003 places every effect (clock, randomness, filesystem, network, environment,
and threads) behind a trait in `libpachinko` with a fake beside it, while `pachinko`
supplies the real implementation. Decision 0008 enforces that boundary mechanically with
`just effects`.

Decision 0041 adds `crates/record-queue` for the queue within a single pocket, isolated
below `libpachinko`. `scripts/check_manifests.py` forbids `record-queue` from depending on
`libpachinko` so `libpachinko` can later depend on `record-queue` without a cycle.

Before queue behaviour is specified in `crates/record-queue/specs/` and implemented in
`crates/record-queue`, we must decide how `record-queue` receives time or any other effect
it needs (if any) without introducing a circular dependency between `record-queue` and
`libpachinko`.

## Goal

Weigh the architectural options, record the maintainer's ruling in an architecture
decision record (updating Decision 0041 or adding a follow-up decision), and align
`crates/record-queue/clippy.toml`, `scripts/check_manifests.py`, and
`scripts/check-effects.sh` with the chosen boundary.

## Non-goals

- Implementing `record-queue` behaviour or writing `crates/record-queue/specs/` rules.
- Defining concrete effect traits before a specification names them (Decision 0003).
- Changing `pachinko`'s runtime or HTTP API.

## Options to weigh

1. **Dedicated effects crate (e.g. `crates/pachinko-effects/` or `crates/effects/`).**
   A small leaf crate holding shared effect traits and fakes (clock, randomness, etc.)
   that both `record-queue` and `libpachinko` can depend on, while `pachinko` supplies
   real implementations. Avoids circular dependencies and keeps one canonical definition
   for each effect trait across the workspace. Trade-off: adds one more crate to the
   workspace, gates, and potential standalone publishing surface if `record-queue` is made
   generally available.
2. **Pure value inputs in `record-queue` (no effect traits).**
   `record-queue` defines no effect traits at all; callers pass plain values (such as
   timestamps, durations, or monotonic positions) into its methods. `libpachinko` owns the
   effect traits and passes readings down to `record-queue`. Trade-off: keeps
   `record-queue` dependency-free and simplest to publish standalone, but works only if
   `crates/record-queue/specs/` needs no effect trait directly.
3. **Crate-local traits in `record-queue`.**
   `record-queue` defines only the minimal traits its own specification names (with fakes
   beside them). `libpachinko` either re-exports them or bridges its own traits to them.
   Trade-off: keeps `record-queue` standalone with zero extra crates, but risks split
   trait definitions or adapter boilerplate between `record-queue` and `libpachinko`.

## Files touched

| File | Change |
| --- | --- |
| `docs/decisions/` | new decision record or amendment to Decision 0041 |
| `docs/decisions/README.md` | register new decision if added |
| `docs/manifest.yml` | register new decision if added |
| `docs/explanation/architecture.md` | update effect-trait ownership if changed |
| `crates/record-queue/clippy.toml` | update `effect:` reason messages to name the ruling |
| `scripts/check_manifests.py` | update crate dependency rules if a new effects crate is added |
| `scripts/check-effects.sh` | include new effects crate in pure-library checks if added |

## Steps

1. Review the three options above against the planned scope of
   `crates/record-queue/specs/` and whether `record-queue` will be published outside
   `pachinko`.
2. Present the trade-off matrix and recommendation to the maintainer and record their
   choice before editing code.
3. Record the decision under `docs/decisions/` (and register it in `docs/manifest.yml` and
   `docs/decisions/README.md` if a new ADR is created).
4. Update `crates/record-queue/clippy.toml` reason messages (and, if Option 1 is chosen,
   scaffold the leaf effects crate and update `scripts/check_manifests.py`,
   `scripts/check-effects.sh`, and `docs/explanation/architecture.md`).

## Acceptance criteria

- A recorded decision states where effect traits live for `record-queue` and
  `libpachinko`, with no circular crate dependencies.
- `crates/record-queue/clippy.toml` ban messages accurately cite that decision and never
  instruct adding a forbidden dependency.
- `just check` passes with a clean worktree.

## Verification

- `just check` passes.
- `just effects` passes.

## Hand-back notes

**Ruling.** On 2026-12-30 the maintainer chose option 2, pure value inputs. It is recorded
in `docs/decisions/0041-record-queue-crate-and-python-bindings.md`.

- `crates/record-queue/specs/record-queue.allium` names no effect. Callers pass an
  `arrival`, a rising integer, in place of a timestamp. `libpachinko` keeps the effect
  traits and can carry a time in the note of a nack.
- Options 1 and 3 were rejected, because nothing in the specification would use a trait.
- Decision 0041 already existed, so `docs/decisions/README.md` and `docs/manifest.yml`
  needed no change.
- `crates/record-queue/clippy.toml`, `scripts/check_manifests.py` and
  `scripts/check-effects.sh` are unchanged. The ban messages already cite decision 0041
  and tell nobody to add a forbidden dependency.
- The ruling landed with the specification, on that work's branch rather than this
  ticket's own.

Output at commit `61d3237`:

```text
$ just effects        # exit 0
effects: libpachinko and record-queue name none of 8 banned crates and use none of 121 banned std APIs;
effects: the fixture trips every ban exactly once, and pachinko trips none.

$ just check          # exit 0
All checks passed and the worktree is unchanged.
```

## Open points

None. Both were answered by the ruling:

- The specification takes a caller-supplied `arrival` and reads no clock.
- `record-queue` needs no effects crate, so publishing it alone would not pull one in.
