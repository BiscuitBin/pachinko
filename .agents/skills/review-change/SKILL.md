---
name: review-change
description: Review a change in this repository against its invariants, specifications, tests, and documentation contract.
---

# Review a change

1. Read `AGENTS.md` and the specification module the change touches. Review the whole diff, not the summary of it.
2. Check the ten invariants in `AGENTS.md` one at a time: specs decide behaviour; `Queue` is the one deep object, each message whole under one lock; the crate exports nothing, and no item is `pub`, which clippy does not hold in `src/main.rs`; no `unsafe`; `queue` uses neither `http` nor `main`; pedantic clippy with `expect` only; the coverage floor intact; `Cargo.lock` the pin with caret ranges and `--locked`; no dependency without the decision-0007 note; error types derive `thiserror::Error`.
3. Check the change against the specification it implements. A rule, guard or threshold decided in code rather than in `docs/specs/` is a finding even when the behaviour looks right.
4. Check the test evidence. A test that only asserts a function was called is not evidence; a test that sends the real queue its messages and asserts the answer and the state left behind is. A queue test that goes round `Checked` skips the invariants, and is a finding unless it says why.
5. Check the boundaries; no gate does. `queue` names nothing of `http`, and `http` states no rule of its own. Nothing outside `queue` reads its state, no lock is held across an await, a refused message changes nothing, and no test waits for real time or stubs a global.
6. Check documentation ownership. A durable fact belongs on the page that owns its topic in `docs/manifest.yml`, added there rather than restated.
7. Check scope. Unrelated refactors, new dependencies and speculative abstractions are findings in themselves.
8. Report findings by severity with `file:line`, what breaks, and the smallest fix. Run `just check` before concluding.
