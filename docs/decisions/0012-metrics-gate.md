---
title: "Decision 0012: The metrics gate"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_metrics_gate]
requires: []
---

# Decision 0012: The metrics gate

## Status

Accepted.

## Context

Clippy's default limits on function length and argument count leave complexity, cohesion,
coupling, and module boundaries largely unchecked. Setting guardrails before domain code
exists lets those numbers shape the code from the start.

## Decision

We will run `rustqual` over each crate through `just metrics`, keeping all limits explicit
in `rustqual.toml` and mirroring shared thresholds in `clippy.toml`. Every limit not in
the table below keeps `rustqual`'s default on purpose.

| Metric | Limit | Reason |
| --- | --- | --- |
| Cognitive complexity | 15 | SonarSource's default; clippy's default is 25 |
| Cyclomatic complexity | 10 | McCabe's ceiling |
| Nesting depth | 4 | Held consistently in both tools |
| Function length | 60 lines | Fits on one screen |
| Parameters | 5 | A sixth usually hides an unnamed struct |
| File length | 500 lines | `rustqual`'s 300 would split a type from its impls |
| Test functions and files | 100 / 1,000 lines | Tables of cases are long without being complex |
| Suppressions | 5% of functions | Keeps suppressions rare |

Recursion is a finding; use an explicit stack whose depth can be bounded where it is read.
Suppressions use one line, `// qual:allow(iosp) reason: "..."`. The budget counts
`#[allow]` and `qual:allow` and excludes `#[expect]`. The first module boundary rule keeps
`libpachinko`'s other modules from using its board, and a fixture breaks each such rule.

We accept compiling `rustqual` from source via `tools-source.txt` because it publishes no
release binary. Any other entry in `tools-source.txt` needs its own decision record.

## Consequences

| Consequence | Kind |
| --- | --- |
| Guardrails shape new domain code before complexity accumulates | Good |
| `rustqual` is a young tool by one author, so upgrades may shift rules | Bad |
| The opinionated IOSP rule cannot be turned off | Bad |
| No probe proves that complexity, cohesion, or coupling sections still measure | Bad |

Exit rule: if two consecutive `rustqual` bumps each require a suppression or threshold
change, move `metrics` to an advisory job and keep boundary rules as tests through
`archaven`. `ast-metrics` is the fallback metrics tool.
