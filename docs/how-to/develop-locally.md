---
title: "Develop locally"
kind: "how-to"
audience: [contributor, maintainer, agent]
canonical_for: [local_development]
requires: []
---

# Develop locally

## Prerequisites

| Tool | Why |
| --- | --- |
| `rustup` | Installs the exact toolchain `rust-toolchain.toml` pins, and provides the only cargo the gate accepts. `~/.cargo/bin` must come ahead of `~/.pixi/bin` on `PATH`, or run `pixi global uninstall rust`. |
| `pixi`, 0.81.0 or newer | Installs every other tool, and the Python environment the hook gate runs on, from `pixi.lock` into the gitignored `.pixi/envs/default`. |
| `just` | The task runner, and the only supported interface to the checks. `pixi global install just` provides one. Any `just` launches the recipes, because the pinned one in the environment runs every nested call and CI; `pixi run --frozen just <recipe>` is the escape hatch when no global `just` is installed. |
| `gh` | Only for the pin-bump commands in [Maintain dependencies](maintain-dependencies.md). |
| `npx`, from Node.js | Only for the Renovate configuration check in [Maintain dependencies](maintain-dependencies.md). |
| A C++ compiler | libfuzzer-sys compiles C++ when `just clippy`, and so `just check`, builds the fuzz crate: the Xcode command-line tools on macOS, `g++` (from `build-essential`) on Ubuntu. [Testing](../reference/testing.md#fuzzing) has the detail. |
| Rosetta 2, on Apple silicon only | Only for `just fuzz`: the pinned cargo-fuzz ships an x86 macOS binary alone. See [Testing](../reference/testing.md#fuzzing). |

No other installer: not uv, not cargo-binstall. `rust-toolchain.toml` names the exact
toolchain and its components, and rustup installs them the first time cargo runs here.
`pyproject.toml` names every other tool and `pixi.lock` pins it, with `tools.txt` and
`tools-source.txt`, one `name@version` per line, the exceptions for what conda-forge
lacks, and `tools/quint/`, an npm project whose lock pins the Quint CLI
([Quint](#quint)).
[Configuration](../reference/configuration.md) has each figure; this page states none.
The page covers Ubuntu and macOS on Apple silicon, the two platforms `pyproject.toml`
solves for. Windows is not supported: the `Justfile` and the Allium installer are
POSIX-only.

## First run

Two tools are installed once per machine, and everything after them comes from this
repository's pins; the C++ compiler, and Rosetta where it applies, come from the operating
system.

The first is rustup. No default toolchain is needed: `rust-toolchain.toml` chooses the
toolchain here, and prek builds its one Rust hook with the pinned toolchain rustup has
already installed. The one-time command is upstream's:

```console
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- --default-toolchain stable --profile minimal
```

The `stable` default it sets is only for use outside this repository; here
`rust-toolchain.toml` overrides it, and `--default-toolchain none` works as well. Any
route that ends with `rustup` on `PATH` and `command -v cargo` printing
`~/.cargo/bin/cargo` is equivalent.

The second, and last, is pixi, with the installer its documentation gives:

```console
curl -fsSL https://pixi.sh/install.sh | sh
```

Copy the command from pixi's installation page on the day rather than from here if the
two differ. `requires-pixi` in `pyproject.toml` is the floor, and a pixi below it refuses
the manifest. These two are the only curl-pipes in this handbook. Then
`pixi global install just`, if nothing else on the machine provides a just.

One hazard catches almost everyone once. A cargo from `pixi global`, Homebrew's `rust`
formula or a Linux distribution ignores `rust-toolchain.toml` and builds with whatever
release it happens to be, so the lint set silently differs from CI's.
`just check-toolchain` refuses it before anything else runs, with one of three lines:

```text
rustup is not installed; see docs/how-to/develop-locally.md
cargo resolves to /home/you/.pixi/bin/cargo, not rustup's proxy
the active toolchain is 1.98.1-aarch64-apple-darwin (overridden by environment variable RUSTUP_TOOLCHAIN); it must be 1.99.1, selected by rust-toolchain.toml
```

The third is a `RUSTUP_TOOLCHAIN` or a `rustup override` outranking the pin; unset the
variable, or run `rustup override unset` in the checkout.

The remedy is `~/.cargo/bin` ahead of `~/.pixi/bin` on `PATH`, or
`pixi global uninstall rust`. The repository's own pixi environment holds no cargo and is
not the hazard; a `pixi global` rust is.

```console
just initialize
```

This installs the pixi environment from `pixi.lock`, installs the pinned toolchain,
refuses a cargo that is not rustup's, installs cargo-hack, cargo-release and cargo-fuzz
from `tools.txt` and rustqual from `tools-source.txt` into `.tools/bin`, then the Allium
checker, the Quint CLI and the Apalache and Rust evaluator it runs, syncs the four Cargo and pixi lockfiles, and installs the
pre-commit hook with every hook environment. Run it once per clone. It needs the network for the pixi environment, the
toolchain, the `tools.txt` binaries, rustqual (a signed build if one exists, otherwise a
build from its crates.io source),
the Allium checker, the Quint CLI's npm packages, Apalache, the Rust evaluator, `cargo fetch` and the hook clones. It never formats, stages,
commits, tags or pushes.

The hook is installed from the primary checkout only, because every worktree shares one
`.git/hooks`. In a secondary worktree `just initialize` says so and skips
`just install-hooks`, and the first `just lint` there clones and builds any hook
environment the primary checkout has not already built, which needs the network too.
`just check` runs `lint` as its third gate and adds no network need of its own, so once
the hook environments exist the whole gate is offline.

`.pixi/envs/default/bin` and `.tools/bin` are both gitignored, and the `Justfile`
prepends them to `PATH`, in that order, for every recipe. They are not on your shell's
`PATH`, so a bare `cargo nextest` from a shell needs
`PATH="$PWD/.pixi/envs/default/bin:$PWD/.tools/bin:$PATH"`, a recipe, or
`pixi run --frozen cargo nextest`.

## Every day

```console
just build
just test
just doc
```

The workspace holds two crates, the library `libpachinko` and the service `pachinko`,
and every one of these recipes covers both, so a change to either crate runs the same
loop. `just build` compiles the workspace with every feature. `just test` runs the unit
and integration tests through nextest, then the doctests; the service's integration
test runs the built binary. `just doc` builds the API documentation for both crates
into `target/doc/`, with warnings as errors, as CI does.

Each gate is also a recipe of its own, such as `just fmt-check`, `just clippy`,
`just coverage` or `just effects`, and running the ones a change touches is quicker
than the whole gate. [Commands](../reference/commands.md) lists every recipe.

## Before handing work back

```console
just fix       # formats and applies the safe automatic repairs
just check     # the whole gate, read-only
```

Of the two, only `just fix` modifies files; outside the pair, `just lock`,
`just lock-upgrade`, `just format` and `just snapshots-accept` write too. Every
check is read-only, and
`just check` proves it by comparing the worktree before and after each recipe.

## Keeping the workspace current

After pulling, re-sync so the installed dependencies match the lockfiles:

```console
just sync
```

It installs a moved `pixi.lock` exactly as committed and fetches what `Cargo.lock`,
`fuzz/Cargo.lock` and `loadgen/Cargo.lock` name.
After `tools.txt` or `tools-source.txt` has moved, run `just install-tools` as well; it
skips a version that is already there. After `tools/quint/package-lock.json` has moved,
run `just install-quint`, then `just install-apalache` and `just install-quint-evaluator`.

## Quint

The Quint CLI is pinned in `tools/quint/` and installed into the worktree by
`just initialize`, or on its own by `just install-quint`, which reaches the network
([decision 0021](../decisions/0021-project-managed-quint-cli.md)). `just check` needs it:
gate 21, `just check-quint`, typechecks every module under `quint/` with it, so a worktree
that has no CLI, or one that is not the pinned version, fails `just check` until
`just install-quint` has run there.

The Quint model of the queue is `quint/pachinko.qnt`
([decision 0022](../decisions/0022-quint-model-of-the-queue.md)). It holds one module,
`pachinko`, whose domains are constants, and at its foot the instance `pachinko_walk`,
which sets them. Run the CLI through its recipe, and name that instance, with
`--main=pachinko_walk`, in a command that needs the constants set:

```console
just quint --version
just quint typecheck quint/pachinko.qnt
just check-quint
just quint verify --main=pachinko_walk --max-steps=5 --verbosity=4 --invariant=Canary quint/pachinko.qnt
```

The last command is a run by hand, not a gate, and it exits 1: `Canary` is false on
purpose after any step, and its counterexample shows that the instance's `init` and `step`
ran. The model declares nothing with Quint's `invariant` qualifier, so a `verify` of it
checks only the properties named on its command line, and a run that names none checks
for deadlocks alone. No gate in `just check` runs `verify`: `just check-quint` proves
only that the modules typecheck.

`just verify-quint` runs the model's checks in full: for each instance at the bound
`quint/verify.txt` gives it, the canary run, the pass over every property, cut into as
many runs as that file says (one if it does not say) and refused unless each property is
in exactly one, and each rule's witness, then each mutant under `quint/mutants/`. It needs
`just install-quint`, `just install-apalache` and `just install-quint-evaluator`, runs
offline, and takes a few minutes, so CI's `quint` job runs it and `just check` does
not. Each of its runs uses a free port of its own, while a `verify` by hand, like the
one above, uses 8822, so never run two of those at once across worktrees. Decision 0022
says what a green run shows, and
[Work with the specifications](work-with-the-specs.md#verify-the-quint-model)
when to run it and how to cut a mutant.

`typecheck` works offline. `run`, `test`, the REPL and a `verify` that reports a
violation or an observation run Quint's Rust evaluator, which `just install-quint-evaluator` installs into
`.quint/` from the archive `tools/quint/evaluator.txt` pins by SHA-256 for this
platform. The recipe refuses `run`, `test`, the REPL and `verify`, whatever `--backend`
they name, until that install is in place and matches its stamp, so Quint never
downloads the evaluator itself through it, unless `just install-quint-evaluator` is
replacing the directory while a run starts, or the installed CLI looks for it elsewhere
through a change the guard's text check does not see. The stamp detects a local change, not a
rewrite of the directory and the stamp together, and gate 2 checks that the pin was
reviewed against the CLI, not that the review was right
([decision 0021](../decisions/0021-project-managed-quint-cli.md)). `verify` and
`compile --target tlaplus` run Apalache, which
`just install-apalache` installs from the archive `tools/quint/apalache.txt` pins by
SHA-256, and which runs on the `openjdk` pixi pins; the `quint` recipe alone puts that
`java` on `PATH`. The recipe refuses `verify` and every `compile` until that install is in
place and matches its stamp, and refuses any option naming Apalache except
`--apalache-config`, so Quint never downloads Apalache itself through it, unless
`just install-apalache` is replacing the tree while a run starts.
`verify` and `compile --target tlaplus` use any Apalache server already listening on
`localhost:8822`, or the one `--server-endpoint` names, whatever Java it runs on, and
start their own only when none answers.
Every recipe sets `QUINT_HOME` to `.quint`, the gitignored `.quint/` directory, and it
must stay exactly that value,
so both land in the worktree and `~/.quint` is never written. A bare `quint`
from your shell is not this one, or is nothing at all.

### Optional: Quint Studio

Quint Studio is Informal Systems' desktop application for Quint. Its installer,
`https://studio.quint.sh/install.sh`, is a curl-pipe that downloads the latest release,
unpinned and with no checksum, installs it system-wide, into `/Applications` on macOS or
`~/.local/bin` on Linux, puts `quint-studio` on your `PATH`, and asks you to sign in with
an account. That is a per-machine choice, made outside this repository: no recipe, gate or
CI job depends on Studio, and the CLI the recipes run is the pinned one above, whatever
Studio installs.

## Related pages

- [Commands](../reference/commands.md)
- [Test and debug](test-and-debug.md)
- [Troubleshooting](../operations/troubleshooting.md)
- [Configuration](../reference/configuration.md)
