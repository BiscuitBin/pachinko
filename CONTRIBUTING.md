# Contributing

Propose a change with a plain pull request from a branch off `main`.

```mermaid
flowchart LR
    Start["Plan change"] -- "behaviour changes" --> Spec["Update specification"]
    Start -- "no behaviour change" --> Test["Write tests"]
    Spec --> Test
    Test --> Code["Write code and docs"]
    Code --> Fix["Run just fix"]
    Fix --> Check["Run just check"]
    Check --> PR["Open pull request"]
    PR --> CI["The check job passes"]
```

## Setup

Install `rustup`, `pixi` 0.83.0 or newer, and `just` on Linux x86-64 or macOS on Apple
silicon; Windows is unsupported. Follow [Develop locally](docs/how-to/develop-locally.md)
to install them. Put `~/.cargo/bin` first on `PATH`, because `cargo` from pixi, Homebrew
or a distribution ignores `rust-toolchain.toml` and fails gate 1.

Run `just initialize`, which needs the network, then run `just check`. The last line must
read: `All checks passed and the worktree is unchanged.` Initialise the primary checkout
before any secondary worktree, because only the primary checkout installs the shared
pre-commit hook.

## Daily loop

Run `just test`, the gate your change touches, `just fix`, then `just check`. Run
`just sync` after pulling.

## Rules and references

| Topic | Owner |
| --- | --- |
| Behaviour | [`docs/specs/pachinko.allium`](docs/specs/pachinko.allium), which wins over the code |
| Build and agent rules | [`AGENTS.md`](AGENTS.md) |
| Architecture rationale | [Architecture decisions](docs/decisions/README.md) |
| Quality checks | [Quality gates](docs/reference/quality-gates.md) |
| First exercise | [Make your first change](docs/tutorials/first-change.md) |

## Proposing a change

Change the specification first when behaviour changes, and land behaviour, tests and docs
together. Add an entry under your crate's `Unreleased` heading in
[`CHANGELOG.md`](CHANGELOG.md), then open a pull request; `check` must pass.

- Add a rationale note for any new crate dependency
  ([decision 0007](docs/decisions/0007-dependency-policy.md)).
- Track planned work as tickets in [`.scratch/tickets/`](.scratch/tickets/README.md), one
  branch and worktree each.
- Merges to `main` publish the API reference
  ([decision 0013](docs/decisions/0013-api-reference-on-github-pages.md)).
- Contributions are licensed under Apache-2.0 with no separate agreement
  ([decision 0006](docs/decisions/0006-apache-2-0.md)).
- Report vulnerabilities privately via [`SECURITY.md`](SECURITY.md).
