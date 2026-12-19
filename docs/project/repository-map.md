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
│   ├── libpachinko/        The library: the queue the specification defines
│   │   ├── Cargo.toml
│   │   ├── README.md
│   │   ├── clippy.toml     The root clippy.toml restated, plus the effects gate's std-API bans
│   │   ├── benches/
│   │   │   ├── version.rs  The smoke benchmark just bench runs
│   │   │   └── workloads.rs The queue's workloads W1 to W5, which just bench runs
│   │   ├── src/
│   │   │   ├── lib.rs      The crate root: the crate docs, the caller's re-exports and version()
│   │   │   ├── queue.rs    Queue, with its operations in queue/
│   │   │   ├── testing.rs  The testing feature's one module
│   │   │   └── ...         clock.rs, lease_ids.rs, records.rs and records/, ids.rs, trace_context.rs, timestamp.rs, config.rs, error.rs
│   │   └── tests/
│   │       ├── queue/      The queue's integration tests, one file per area, and the walk
│   │       ├── records_contract.rs  MemoryRecords against the store contract
│   │       └── testing_feature.rs   The guard that fails a test run without the testing feature
│   └── pachinko/           The service: the queue over HTTP/JSON, on tokio
│       ├── Cargo.toml
│       ├── README.md
│       ├── src/
│       │   ├── lib.rs      run(), which reads the command line, and exit_code()
│       │   ├── main.rs     The one-line main: run() on standard output, then the exit code
│       │   └── ...         serve.rs, http.rs and http/, actor.rs, config.rs, clock.rs, lease_ids.rs, error.rs
│       └── tests/
│           └── ...         binary.rs, http.rs, batch_publish.rs, record_names.rs and trace_context.rs
├── fuzz/                   The fuzz crate, outside the workspace, with its own lockfile
│   ├── Cargo.toml
│   ├── Cargo.lock          The pin for the fuzz crate's separate graph
│   └── fuzz_targets/
│       └── smoke.rs        The smoke target just fuzz runs
├── loadgen/                The load generator, outside the workspace, with its own lockfile
│   ├── Cargo.toml
│   ├── Cargo.lock          The pin for the load generator's separate graph
│   └── src/                main.rs, client.rs, workloads.rs, probe.rs and report.rs
├── double/                 The Python double of the specification, outside the workspace
│   ├── README.md           The reader's guide: the specification mapped to the code, and a walkthrough
│   ├── diagrams/           The SVG figures SPEC-NOTES.md shows
│   ├── pachinko_double/    The package: the queue, its rule tables and the invariant checker
│   ├── tests/              Its unittest suite, which just python-double runs
│   └── SPEC-NOTES.md       The findings for the maintainer, then every note on the specification
├── tests/fixtures/
│   └── effects-violation/  The effects probe's fixture: breaks every ban once
├── docs/                   This handbook, plus specs/ and decisions/
│   ├── manifest.yml        Every page and record: its title, kind, audience and the topics it owns
│   ├── specs/              The Allium modules: behaviour is decided here
│   └── decisions/          The decision records and their index
├── quint/                  The Quint model of the queue, derived from the specification
│   ├── pachinko.qnt        The module pachinko, and its instance pachinko_walk at its foot
│   ├── verify.txt          Each instance's bound, and the shards its pass and mutants are cut into
│   ├── costs.txt           Measured property and mutant costs used to cut shards (decision 0031)
│   └── mutants/            The seeded mutants, one patch each, that must be caught
├── scripts/                The first-run script, the effects gate, the diagrams script, the Quint, smolvm, Quint Studio and CI exempt-list scripts, and their unit tests under tests/
├── .scratch/               Work orders: the tickets and one directory per series (decision 0036)
│   ├── tickets/            The tickets and the conventions every ticket obeys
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
├── tools/quint/            The Quint CLI's npm project: package.json, its lock and .npmrc; apalache.txt and evaluator.txt, the Apalache and Rust evaluator pins
├── tools/smolvm/           smolvm.txt, the smolvm pin
├── tools/quint-studio/     studio.txt, Quint Studio's pin; the Smolfile, provision.sh, git-wrapper.sh and snapshot.txt of its machine
├── .pre-commit-config.yaml  .pre-commit-fix.yaml   The hooks prek runs, and the set just fix runs
├── .markdownlint-cli2.jsonc  lychee.toml  _typos.toml   The prose and link checkers
├── .editorconfig  .gitattributes  .gitignore   Editor, line-ending and ignore rules
├── README.md  CHANGELOG.md  SECURITY.md  LICENSE   The front page, the history, reporting, Apache-2.0
└── target/ .pixi/ .tools/ .quint/ ai_tmp/ mutants.out/   Gitignored; never committed
```

The effects gate's std-API bans live in `crates/libpachinko/clippy.toml`, which clippy
reads for libpachinko alone in place of the root file, so it restates every root line.

## What each part is responsible for

| Directory | Responsibility |
| --- | --- |
| `crates/libpachinko/src/` | The library. It holds the domain `docs/specs/pachinko.allium` defines: `Queue` in `queue.rs` and `queue/`, the names and values in `ids.rs` and `timestamp.rs`, the bounded trace context in `trace_context.rs`, the config in `config.rs` and one error enum per operation in `error.rs`, all private modules; the `Clock` and `LeaseIds` effect traits with their fakes in `clock.rs` and `lease_ids.rs` and the store seam in `records.rs` and `records/`, the three public seam modules; and `testing.rs`, the `testing` feature's module. `lib.rs` holds the crate docs, the re-exports that make the crate root the caller's interface, and `version()`. It performs no effect itself; [Architecture](../explanation/architecture.md) explains the effects boundary. Every public item is documented, and its example is a test. |
| `crates/pachinko/src/` | The service, the only place effects happen. `lib.rs` holds `run()`, which reads the command line and takes the writer it writes to, and `exit_code()`; `main.rs` calls both and holds nothing else. `serve.rs` runs the tokio server and its shutdown, `http.rs` and `http/` the routes and the error codes, `actor.rs` the owner task that holds the queue, `config.rs` the flags, and `clock.rs` and `lease_ids.rs` the real effects. |
| `crates/libpachinko/tests/` | Integration tests of the library: `queue/`, one file per area of the specification plus the invariant walk, `records_contract.rs`, and `testing_feature.rs`, the guard that fails a test run without the `testing` feature. |
| `crates/pachinko/tests/` | Integration tests. `binary.rs` runs the built binary and asserts its line, its standard error and its exit status, and starts and stops `serve`; `http.rs`, `batch_publish.rs`, `record_names.rs` and `trace_context.rs` drive the routes over HTTP. Unit tests sit in the module they test, a stated deviation recorded in [decision 0009](../decisions/0009-rust-quality-gate.md). |
| `crates/libpachinko/benches/` | Benchmarks. `version.rs` is a divan smoke benchmark of `version()`, and `workloads.rs` times the queue's workloads W1 to W5 at three pocket counts; both run by hand through `just bench` and never in CI or the gate, because its timings measure the machine. |
| `fuzz/` | The fuzz crate, `libpachinko-fuzz`, outside the workspace and pinned by its own `fuzz/Cargo.lock`. Its one target, `fuzz_targets/smoke.rs`, smoke-tests the harness until the specifications supply real targets; `just fuzz` runs it, and so does the weekly `fuzz` workflow. |
| `loadgen/` | The load generator, `pachinko-loadgen`, outside the workspace and pinned by its own `loadgen/Cargo.lock`. It names no workspace crate and speaks HTTP to a running `pachinko serve`: closed-loop publish, batch, consume and mix workloads and the lapse probe. `just loadgen` runs it and `just test-loadgen` runs its unit tests, by hand and never in CI or the gate, because its timings measure the machine. |
| `double/` | A minimal Python implementation of the domain, derived from `docs/specs/pachinko.allium` alone, for a reader who judges the specification in Python rather than Rust. `README.md` is that reader's guide: it maps each entity, rule and invariant of the specification to the class, table or checker entry that holds it, and walks Scenarios A to D through the double's API as doctests the suite runs. `pachinko_double/` holds the package, standard library only: `Queue` with its one apply step, a rule table per trigger, and a checker of all 48 invariants over an immutable snapshot. `tests/` holds its `unittest` suite, and `SPEC-NOTES.md` the findings the specification's maintainer reads first, then every note behind them. `just python-double` runs it, outside `just check` and CI. It is no part of either crate and no test oracle for the Rust. |
| `docs/specs/` | The Allium specifications. Behaviour is decided here, not in code. Today it holds one module, `pachinko.allium`, the root, which declares the queue's entities, rules, surfaces and invariants. |
| `docs/decisions/` | The decision records, one file each, and `README.md`, their index. |
| `quint/` | The Quint model of the queue. `pachinko.qnt` holds one module, `pachinko`, derived from `docs/specs/pachinko.allium` and never leading it, with the instance `pachinko_walk` at its foot; the file's header lists what it does not model yet. `verify.txt` gives each instance the bound it is verified at and the number of shards its pass and mutants are cut into, one without a line (for an instance with patches in the case of mutants); `costs.txt` holds the measured per-property and per-mutant costs used to cut pass shards and mutant shards ([decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md)); and `mutants/` holds the seeded mutants, `diff -u` patches against `pachinko.qnt`. `just check-quint`, gate 21, typechecks every `.qnt` file here, runs the offline Quint helper unit tests under `scripts/tests/`, and runs no `verify`; `just verify-quint` (and in CI, `just verify-quint-part` across `quint-part` joined by `just verify-quint-join` in `quint`, both held to 1170 s by `just check-quint-ceiling`) verifies the model, its witnesses and its mutants. [Decision 0022](../decisions/0022-quint-model-of-the-queue.md) and [decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md) are the records. |
| `scripts/` | `initialize.sh`, the first-run script; `check-effects.sh`, the effects gate `just effects` runs; `diagrams.py`, which `just diagrams` runs to draw the handbook's SVG diagrams and `just check-docs` and the `diagrams` pre-commit hook run with `--check` to verify every SVG under `docs/` matches the script; `install-apalache.sh`, which `just install-apalache` and the `quint` recipe's guard run; `check-apalache-pin.sh`, the Apalache pin check `just lock-check` runs; `install-quint-evaluator.sh`, which `just install-quint-evaluator` and the `quint` recipe's second guard run; `check-quint-evaluator-pin.sh`, the evaluator pin check `just lock-check` runs; `check-quint.sh`, the Quint typecheck and helper-test gate `just check-quint` runs; `verify-quint.sh`, which `just verify-quint`, `just verify-quint-part` and `just verify-quint-join` run, with `verify-quint-model.py`, the helper it and `just check-quint-ceiling` run to read the parsed model, to cut the pass and each instance's mutants by measured cost (`costs.txt`, [decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md)) into shards, to refuse shards that do not hold every item exactly once, to hash and re-check inputs, to write version-2 receipts, to check receipts and both cost cuts for the join and to enforce CI's 1170 s elapsed ceiling, with offline `unittest` suites in `tests/test_verify_quint_ceiling.py` and `tests/test_verify_quint_model.py` (`just check-quint`, gate 21); `ci_quint_exempt.py` and `quint-exempt-paths.txt`, the CI Quint exempt-list classifier and exempt paths file `just ci-changes` runs, beside `quint_needed.py` and `quint-local-paths.txt`, the local Quint classifier and local path classes `just quint-needed` runs, and `shell_fences.py`, the `shell-fences` ticket hook, with unit tests in `tests/test_ci_quint_exempt.py`, `tests/test_quint_needed.py` and `tests/test_shell_fences.py` (`just test-ci-changes`, gate 22; [decision 0028](../decisions/0028-ci-quint-exempt-paths.md)); `install-smolvm.sh`, which `just install-smolvm` runs and whose `--check` the launcher runs; `check-smolvm-pin.sh`, the smolvm pin check `just lock-check` runs; `smolvm.sh`, the launcher `just smolvm` and `just smolvm-purge` run, which keeps smolvm's machine state outside the worktree; `install-quint-studio.sh`, which `just install-quint-studio` runs and whose `--check` `studio.sh` runs; `check-quint-studio-pin.sh`, the Quint Studio pin check `just lock-check` runs; and `studio.sh`, which `just studio` runs: `up`, `status`, `stop` and `down` of Quint Studio's machine and `mcp`, its MCP server, every smolvm call through the launcher ([decision 0024](../decisions/0024-quint-studio-machine.md), [Run Quint Studio](../how-to/run-quint-studio.md)). The two validators, the allium installer and runner, the gate runner and the ripsecrets wrapper are console scripts of `biscuit-games-tooling`, pinned in `pyproject.toml`. |
| `.scratch/` | Tracked work orders ([decision 0036](../decisions/0036-work-orders-under-scratch.md)): `.scratch/tickets/` holds the T tickets, their `README.md` and `CONVENTIONS.md`, the conventions every ticket obeys; the sibling directories (`apalache/`, `python-double/`, `quint-model/` and `quint-studio/`) hold one series each. |
| `.agents/skills/` | Canonical agent procedures. The two bridge trees, `.claude/skills/` and `.codex/skills/`, point at them and add nothing. |
| `allium-skill-reference/` | Vendored reference material for the Allium skills, kept outside `.agents/` and ignored by every linter ([decision 0010](../decisions/0010-skill-reference-material.md)). |
| `.pixi/envs/default/bin` | Every tool `pyproject.toml` pins and the tooling package's console scripts, installed from `pixi.lock`. First on `PATH` inside every recipe, and also on `PATH` under `pixi run`, which the hooks use, and in every CI step after the setup action activates the environment; it is not on a plain shell's `PATH`. |
| `.github/workflows/` | `ci.yml`, the gate on every pull request and push to `main`, with the `check` job that aggregates the required ones; `audit.yml`, the weekly and per-pull-request advisory check; `mutants.yml` and `fuzz.yml`, the weekly reports; `pages.yml`, which deploys the API reference; and `release.yml`, which runs on a release tag. |
| `.tools/bin` | cargo-hack, cargo-release and cargo-fuzz from `tools.txt`, rustqual from `tools-source.txt`, and the Allium checker. On `PATH` inside every recipe, after the pixi environment. |
| `.tools/smolvm/` | The smolvm release `just install-smolvm` unpacked and stamped, run only by `just smolvm`. Beside it, the install lock `.tools/smolvm.lock` and this worktree's id, `.tools/smolvm-state-id`; the machine state itself lives outside the worktree ([Develop locally](../how-to/develop-locally.md#smolvm)). |
| `.tools/quint-studio/` | Quint Studio's AppImage, `quint-studio.AppImage`, and its stamp, which `just install-quint-studio` installed only when the AppImage's SHA-256 is the one `tools/quint-studio/studio.txt` pins. Beside it, the install lock `.tools/quint-studio.lock`. Both ignored ([decision 0024](../decisions/0024-quint-studio-machine.md#studios-pin-and-what-it-does-not-cover)). |
| `tools/quint-studio/` | `studio.txt`, Quint Studio's pin, and Studio's machine: `Smolfile`, its settings, which `just studio` refuses unless they are exactly the approved ones; `provision.sh`, which `up` runs once in a new machine to install the guest's packages from the snapshot, install the git wrapper and extract the AppImage; `git-wrapper.sh`, the guest's `git`, which sends the objects git adds to the mounted repository to the machine's own disk; and `snapshot.txt`, the `snapshot.debian.org` timestamp of those packages ([Run Quint Studio](../how-to/run-quint-studio.md)). |
| `.tools/studio-empty/` | The empty directory, mode 0555, that `just studio` mounts over each path it hides from the guest. Ignored. |
| `tests/fixtures/effects-violation/` | The effects gate's probe. A crate that is its own workspace, with a committed `Cargo.lock` and an empty offline path dependency named for each banned crate, one of them reached only transitively. It breaks every ban on libpachinko exactly once, and `just effects` fails unless every ban fires there. |
| `target/` | Cargo's build output. `just coverage` writes its report under `target/llvm-cov/`. |

Which of these may import which is not a matter of taste; see
[Layering and dependency direction](../explanation/layering.md).

## Related pages

- [Architecture](../explanation/architecture.md)
- [Commands](../reference/commands.md)
