---
title: "Repository map"
kind: "project"
audience: [contributor, maintainer, agent]
canonical_for: [repository_layout]
requires: []
---

# Repository map

The repository root is a Cargo workspace with two members under `crates/`: the library
at `crates/libpachinko` and the service at `crates/pachinko`. The service depends on the
library and the library never on the service.

```text
.
├── Cargo.toml              The workspace: members, shared package fields, lints, profiles
├── Cargo.lock              The pin for every workspace crate; the build gates pass --locked
├── rust-toolchain.toml     The exact toolchain and its components
├── tools.txt               Tools conda-forge lacks, from release binaries into .tools/bin
├── tools-source.txt        Tools conda-forge lacks with no release binary, built into .tools/bin
├── rustfmt.toml            Rust formatting
├── clippy.toml             Clippy's thresholds and disallowed types; the lint table is in Cargo.toml
├── rustqual.toml           The metrics gate's thresholds, run once per crate
├── taplo.toml              TOML formatting and lint
├── deny.toml               Licences, bans, sources and advisories
├── renovate.json           Which pins Renovate proposes moving, and how they are grouped
├── Dockerfile              The service's container image, built in CI and pushed nowhere
├── .dockerignore           What the image build leaves out of its context
├── .config/nextest.toml    The test runner's profiles
├── crates/
│   ├── libpachinko/        The library (stub until the MVP is built from the specification)
│   │   ├── Cargo.toml
│   │   ├── README.md
│   │   ├── clippy.toml     The root clippy.toml restated, plus the effects gate's std-API bans
│   │   └── src/
│   │       └── lib.rs      The crate root: crate docs and version()
│   └── pachinko/           The service (stub until the MVP is built from the specification)
│       ├── Cargo.toml
│       ├── README.md
│       ├── src/
│       │   ├── lib.rs      run(), which writes pachinko <version>
│       │   └── main.rs     The one-line main: run() on standard output
│       └── tests/
│           └── binary.rs   Runs the built binary and asserts its version line
├── double/
│   └── diagrams/           The SVG figures of the removed Python double
├── tests/fixtures/
│   └── effects-violation/  The effects probe's fixture: breaks every ban once
├── docs/                   This handbook, plus specs/ and decisions/
│   ├── manifest.yml        Every page and record: its title, kind, audience and the topics it owns
│   ├── specs/              The Allium modules: behaviour is decided here
│   └── decisions/          The decision records and their index
├── scripts/                The first-run script, the effects gate, the diagrams script and the shell-fences hook
├── .scratch/               Work orders (decision 0036) and research reports
│   ├── tickets/            The tickets and the conventions every ticket obeys
│   ├── research/           Prior-art research reports (such as apache-iggy/)
│   └── ...                 apalache/, python-double/, quint-model/ and quint-studio/
├── .agents/skills/         Canonical agent procedures
├── .claude/  .codex/       Thin bridges to the skills, and Claude Code's shared settings
├── allium-skill-reference/ Reference material the Allium skills link to
├── .github/                The workflows under workflows/ and the composite setup action
├── AGENTS.md               Engineering conventions and the agent working agreement
├── CLAUDE.md               A pointer to AGENTS.md, as is .github/copilot-instructions.md
├── Justfile                Every supported command
├── pyproject.toml          The pixi manifest: every other tool, Python and prek
├── pixi.lock               The pin for everything pyproject.toml names
├── .pre-commit-config.yaml  .pre-commit-fix.yaml   The hooks prek runs, and the set just fix runs
├── .markdownlint-cli2.jsonc  lychee.toml  _typos.toml   The prose and link checkers
├── .editorconfig  .gitattributes  .gitignore   Editor, line-ending and ignore rules
├── README.md  CHANGELOG.md  SECURITY.md  LICENSE   The front page, the history, reporting, Apache-2.0
└── target/ .pixi/ .tools/ ai_tmp/ mutants.out/   Gitignored; never committed
```

The effects gate's std-API bans live in `crates/libpachinko/clippy.toml`, which clippy
reads for libpachinko alone in place of the root file, so it restates every root line.

## What each part is responsible for

| Directory | Responsibility |
| --- | --- |
| `crates/libpachinko/src/` | The library, currently a stub (`lib.rs` alone, exporting `version()`) until the MVP is built from `docs/specs/pachinko.allium` ([decision 0037](../decisions/0037-clean-slate.md)). It performs no effect itself; [Architecture](../explanation/architecture.md) explains the effects boundary. Every public item is documented, and its example is a test. |
| `crates/pachinko/src/` | The service, the only place effects happen, currently a stub until the MVP is built ([decision 0037](../decisions/0037-clean-slate.md)). `lib.rs` holds `run()`, which writes `pachinko <version>` to the writer it is given; `main.rs` calls `pachinko::run(&mut io::stdout())` and holds nothing else. |
| `crates/pachinko/tests/` | Integration tests. `binary.rs` runs the built binary and asserts its exit status and its version line. Unit tests sit in the module they test, a stated deviation recorded in [decision 0009](../decisions/0009-rust-quality-gate.md). |
| `double/diagrams/` | The SVG figures of the removed Python double, kept by the maintainer's choice ([decision 0037](../decisions/0037-clean-slate.md)). |
| `docs/specs/` | The Allium specifications. Behaviour is decided here, not in code. Today it holds one module, `pachinko.allium`, the root, which declares the queue's entities, rules, surfaces and invariants. |
| `docs/decisions/` | The decision records, one file each, and `README.md`, their index. |
| `scripts/` | `initialize.sh`, the first-run script; `check-effects.sh`, the effects gate `just effects` runs; `diagrams.py`, which `just diagrams` runs to draw the handbook's SVG diagrams and `just check-docs` and the `diagrams` pre-commit hook run with `--check` to verify every SVG under `docs/` matches the script; and `shell_fences.py`, the `shell-fences` ticket hook. The two validators, the allium installer and runner, the gate runner and the ripsecrets wrapper are console scripts of `biscuit-games-tooling`, pinned in `pyproject.toml`. |
| `.scratch/` | Tracked work orders ([decision 0036](../decisions/0036-work-orders-under-scratch.md)) and research reports: `.scratch/tickets/` holds the T tickets, their `README.md` and `CONVENTIONS.md`, the conventions every ticket obeys; the sibling work-order directories (`apalache/`, `python-double/`, `quint-model/` and `quint-studio/`) hold one series each; and `.scratch/research/` holds prior-art research reports, not work orders (such as `apache-iggy/`). |
| `.agents/skills/` | Canonical agent procedures. The two bridge trees, `.claude/skills/` and `.codex/skills/`, point at them and add nothing. |
| `allium-skill-reference/` | Vendored reference material for the Allium skills, kept outside `.agents/` and ignored by every linter ([decision 0010](../decisions/0010-skill-reference-material.md)). |
| `.pixi/envs/default/bin` | Every tool `pyproject.toml` pins and the tooling package's console scripts, installed from `pixi.lock`. First on `PATH` inside every recipe, and also on `PATH` under `pixi run`, which the hooks use, and in every CI step after the setup action activates the environment; it is not on a plain shell's `PATH`. |
| `.github/workflows/` | `ci.yml`, the gate on every pull request and push to `main`, with the `check` job that aggregates the required ones; `audit.yml`, the weekly and per-pull-request advisory check; `mutants.yml`, the weekly report; `pages.yml`, which deploys the API reference; and `release.yml`, which runs on a release tag. |
| `.tools/bin` | cargo-hack and cargo-release from `tools.txt`, rustqual from `tools-source.txt`, and the Allium checker. On `PATH` inside every recipe, after the pixi environment. |
| `tests/fixtures/effects-violation/` | The effects gate's probe. A crate that is its own workspace, with a committed `Cargo.lock` and an empty offline path dependency named for each banned crate, one of them reached only transitively. It breaks every ban on libpachinko exactly once, and `just effects` fails unless every ban fires there. |
| `target/` | Cargo's build output. `just coverage` writes its report under `target/llvm-cov/`. |

Which of these may import which is not a matter of taste; see
[Layering and dependency direction](../explanation/layering.md).

## Related pages

- [Architecture](../explanation/architecture.md)
- [Commands](../reference/commands.md)
