---
title: "Decision 0021: A project-managed Quint CLI"
kind: "decision"
audience: [maintainer, agent]
canonical_for: [decision_quint_cli]
requires: []
---

# Decision 0021: A project-managed Quint CLI

**Note, 2026-12-26 (amended by [decision 0037](0037-one-crate-one-queue.md)).** Only a number
changed: `just check-quint`, gate 21 below, is now gate 16.

## Context

Quint is an executable specification language from Informal Systems, with a simulator,
a test runner and a model checker behind one command, `quint`. This repository wants it
for executable models of the queue beside the Allium specifications, and wants it the
way it holds every other tool: pinned by a lockfile, installed into the worktree, and
never on the machine's global `PATH`.

The CLI is published to npm as `@informalsystems/quint`, which needs Node 18 or newer.
conda-forge does not package it, so `pixi.lock` cannot name it, and it is not a Rust
crate, so neither `tools.txt` nor cargo-binstall can install it
([decision 0011](0011-tool-manager.md)). conda-forge does package Node.

Quint also installs things of its own on first use. `quint run`, `quint test` and the
REPL default to the Rust evaluator, which the 0.34.0 package downloads from Quint's GitHub
releases at a version it pins, `v0.8.0`. `quint verify`, and `quint compile --target tlaplus`,
left to the CLI, download Apalache, `0.62.4`, the same way, and run it on a Java runtime. Both land in `QUINT_HOME`, which defaults
to `~/.quint`, and the CLI checks neither download against a checksum; the Decision below
has the recipes install Apalache instead. `quint typecheck`
downloads nothing.

Informal Systems also ships Quint Studio, a desktop application, through a curl-pipe
installer that fetches the unpinned latest release with no checksum, installs it into
`/Applications` or `~/.local/bin` and expects an account login. Nothing about that
installer can be pinned or kept inside a worktree;
[decision 0024](0024-quint-studio-machine.md) records how the repository holds Studio
instead.

## Decision

pixi pins Node: `nodejs` in `pyproject.toml` at an exact LTS version, held in
`pixi.lock` like every other tool. npm, which comes with it, installs the CLI from a
project of its own under `tools/quint/`: `package.json` names `@informalsystems/quint`
at an exact version and `package-lock.json` holds the integrity hash of every package in
its closure. `tools/quint/.npmrc` saves exact versions and turns off funding notices,
audit calls, the update notifier and every install script. The registry package needs
none, and the one script in its closure, protobufjs's, does nothing the CLI uses.

The `Justfile` owns every use:

- `just install-quint` runs `npm ci` into the gitignored `tools/quint/node_modules/`.
  It reaches the network, and `just initialize` runs it.
- `just lock` and `just lock-upgrade` relock the npm project beside the Cargo and pixi
  locks, and `just lock-check` runs `npm ci --dry-run --offline`, which installs and
  fetches nothing, so a manifest the lock does not satisfy fails gate 2.
- `just quint <args>` runs the installed package's entry point by path, the package the
  guard checks, so a worktree without the install fails rather than falling through to
  another `quint` on `PATH`.
- The `Justfile` exports `QUINT_HOME` as `.quint`, the gitignored `.quint/` directory, so the evaluator and
  Apalache stay in the worktree rather than in the home directory. It must stay
  `.quint`: the installer and the `quint` recipe refuse any other value.
- `tools/quint/apalache.txt` pins Apalache, `0.62.4`, by the SHA-256 of the release's
  `apalache.tgz`, which matches the release's own `sha256sum.txt`. `just install-apalache`
  downloads that archive, checks it, and installs it into
  `.quint/apalache-dist-0.62.4/apalache`, where Quint looks before it downloads one
  itself, with a stamp recording what it installed. It reaches the network unless the
  stamped install is already in place, refuses a pin the installed CLI's
  `DEFAULT_APALACHE_VERSION_TAG` disagrees with, and `just initialize` runs it after
  `just install-quint`.
- `just lock-check` also fails unless the pin file's `quint=` is the version
  `tools/quint/package.json` and `package-lock.json` pin, so a move of the CLI fails gate 2
  until the Apalache pin has been reviewed against it. It checks that the review was
  recorded, not that it was right; the installer checks the tag.
- The `quint` recipe guards every run, offline and read-only. Its first guard, Apalache's,
  refuses any option whose name contains `apalache` except `--apalache-config`. It
  checks nothing more for Apalache when there are no arguments (the REPL), when the
  first is `parse`, `typecheck`, `run`, `test`, `repl` or `docs`, or when the only one
  is `--help` or `--version`; every other run,
  `verify`, `compile` to any target, `verify --help` and a leading option among them,
  needs the stamped install and pixi's Java, and is refused naming `just install-apalache`
  or `just sync`.
- `tools/quint/evaluator.txt` pins the Rust evaluator: `evaluator=`, the CLI's
  `QUINT_EVALUATOR_VERSION` (`v0.8.0`), and one `sha256.<platform>=` for each pixi
  platform, the SHA-256 of that platform's release archive. `just install-quint-evaluator`
  asks pixi's `node` for `process.platform` and `process.arch`, as the CLI does, downloads
  that platform's archive, checks it and the one regular file it must hold, and installs
  it into `.quint/rust-evaluator-v0.8.0/`, where Quint looks before it downloads one
  itself, with a stamp recording what it installed. It reaches the network unless the
  stamped install is already in place, refuses a pin the installed CLI's
  `QUINT_EVALUATOR_VERSION` disagrees with, and `just initialize` runs it after
  `just install-apalache`.
- `just lock-check` fails the same way unless `tools/quint/evaluator.txt`'s `quint=` is
  the version both npm files pin, and unless it holds one hash for each platform
  `pyproject.toml` lists and no other. It checks that the review was recorded, not that
  it was right; the installer checks the constant.
- The `quint` recipe's second guard, offline and read-only too, needs the evaluator's
  stamped install unless the first argument is `parse`, `typecheck`, `compile` or `docs`,
  or the only one is `--help` or `--version`, and refuses naming
  `just install-quint-evaluator`. It never reads `--backend`, so it fails closed:

  | Arguments | Apalache | Evaluator |
  | --- | --- | --- |
  | none (the REPL), or first `repl` | not needed | needed |
  | first `run` or `test` | not needed | needed |
  | first `parse`, `typecheck` or `docs` | not needed | not needed |
  | first `compile` | needed | not needed |
  | only `--help` or only `--version` | not needed | not needed |
  | anything else: `verify`, a leading option, an unknown word | needed | needed |

  The recipe also unsets `NODE_OPTIONS`, so a preload cannot change what the CLI reads
  after both guards passed, and the proxy variables (`grpc_proxy`, `http_proxy`,
  `https_proxy` and their upper-case forms), which the CLI's gRPC client would send even
  its loopback connection to Apalache through.

`just sync` does not install the CLI. The setup action runs `sync` in every CI job, and
only the `documents` job and the release workflow run gate 21, `just check-quint`, which
[decision 0022](0022-quint-model-of-the-queue.md) records, so each installs the CLI as a
step of its own.

The gate over the Quint modules is gate 21, `just check-quint`
([decision 0022](0022-quint-model-of-the-queue.md)); there was none before the first
module, `quint/pachinko.qnt`, because a gate over zero files asserts nothing. The change
that added the first module added `check-quint`, running `quint typecheck`, which is
offline, to `just check` and to the recipe list in `pyproject.toml`, and added
`just install-quint` to the CI job that runs it.

`quint verify` and TLA+ compilation run Apalache, which needs Java. pixi pins
conda-forge's `openjdk` exactly in `pyproject.toml`, and the `quint` recipe alone puts its
`java` first on `PATH`, since Apalache's launcher runs the first `java` there and ignores
`JAVA_HOME`. No `just check` gate runs either command; in CI, the legs of `quint-part` run
`verify` through `just verify-quint-part` and `quint` runs none, joining their receipts
through `just verify-quint-join` (amendments of 2026-12-01 and 2026-12-08, below).

Quint Studio is not part of this decision.
[Decision 0024](0024-quint-studio-machine.md) brings it under the repository, run in a
smolvm machine that the repository pins and manages, and replaces the sentence that
stood here, that Studio stays outside the repository. `just install-quint-studio`
installs Studio's pinned AppImage, `just studio` runs it in a machine (decision 0024),
and no gate or CI job installs or runs it.

## Consequences

`tools/quint/package-lock.json` is a fifth lockfile, with a manager of its own beside
cargo and pixi. Renovate's npm manager reads it, held for dashboard approval like every
other tool pin; moving the pin by hand is an edit to `package.json` and `just lock`, as
[Maintain dependencies](../how-to/maintain-dependencies.md) describes. Renovate does not
track `tools/quint/apalache.txt` or `tools/quint/evaluator.txt`, so its `quint` pull
request fails gate 2 until someone reviews both pins against the new CLI.

Apalache is checked the way [decision 0005](0005-project-managed-allium-cli.md) checks
allium, by a hand-computed checksum, because the recipe downloads it rather than the CLI.
The guarantee has limits. The stamp detects a local change to the tree against the
installer's record, not a rewrite of tree and stamp together. It holds for
non-concurrent use: a guarded `verify` or `compile` that runs while
`just install-apalache` is replacing the tree finds no launcher, and Quint downloads
Apalache itself, unchecked; the next guarded run refuses that unstamped tree.

On 2026-11-25 the evaluator was pinned by checksum, per platform, the way Apalache
is. Upstream publishes no checksum file for it; each pinned hash is of one
download over TLS, hashed with two tools, and agreed with the digest GitHub reports for
the release asset, which comes from the same host and so is not an independent check.
The guarantee has the same limits as Apalache's. Gate 2 checks that the evaluator's pin
was reviewed against a new CLI, not that the review was right: the constant lives only
in the installed package, which the installer reads. The stamp detects a local change
to the directory against the installer's record, not a rewrite of the directory and
stamp together. The installer and the guard read the installed CLI's text, not what
`node` loads: they check the lines that name the evaluator's version, its asset, its
release and the directory it is looked up in, so a release that changes any of those
lines is refused, but a change to the lookup elsewhere in the CLI is not detected,
whether a release makes it or an in-place edit does, so every bump of the CLI reads
that lookup by hand. It holds for
non-concurrent use: a guarded run that starts while
`just install-quint-evaluator` is replacing the directory can find no executable, and
Quint downloads the evaluator itself, unchecked; the next guarded run refuses that
unstamped directory. Only the `osx-arm64` archive was installed and run before this
landed; the `linux-64` one is first unpacked wherever it is first installed.

`tools/quint/node_modules/` and `.quint/` must stay ignored by Git. `just check`
snapshots the worktree between recipes, so files Git could see would abort the run.

Contributors need no global Node. The pixi environment's `node` and `npm` are first on
every recipe's `PATH`, so a Node installed elsewhere on the machine is never used here.

Java is in the default environment, so `just sync` installs it in every worktree and CI
job, though only `just quint` uses it. On macOS it roughly doubled the environment, from
about 337 MiB to 670 MiB; on linux-64 it brings 43 further packages, among them X11,
fonts, ALSA and CUPS libraries.

Quint talks to Apalache as a server on `localhost:8822`. It uses any server already
listening there, or the one `--server-endpoint` names, whoever started it and on
whatever Java, and starts its own, from the checked tree on pixi's Java, only when none
answers. The guard cannot see which Apalache such a server runs, and a remote
`--server-endpoint` is a network connection the recipe does not refuse.

On 2026-12-01 `just verify-quint` came to run `verify`
([decision 0022](0022-quint-model-of-the-queue.md) says what it checks). CI's `quint`
job runs the recipe and is among the `needs` of the required `check` job; no
`just check` gate runs it, and `just check` stays offline. That is the gate needing
`quint verify` that this record named as reopening it, and the recipe answers the
question of which server it talks to as follows. Before every run it has the OS assign
a free loopback port P, refuses an assigned 8822, and probes P on `127.0.0.1`, `::1`
and every address `localhost` resolves to, failing if P is busy, if the probe cannot
tell, or if `localhost` resolves off loopback. It passes
`--server-endpoint=localhost:<P>` and no other. Straight after every run, before
waiting for P or running the launch check, it fails the run if the log holds
Apalache's `Error while starting Apalache server: Failed to bind to address` (reporting
that the launched server could not bind and advising to run the recipe again, with no
retry), any other `Error while starting Apalache server:` (reporting that it failed
while starting), or Quint's `Apalache server exited with code <n>, exiting as well`
(with a numeric code or `null`, reporting that it exited before the run ended).
Otherwise P must be free again within 10 seconds, and the run's log must hold,
once each, Quint's `No running Apalache server found, launching...`,
`Launching Apalache server on localhost:<P>` and `Started Apalache server on pid=<n>`,
Apalache's `The Apalache server is running on port <P>. Press Ctrl-C to stop.`, and no
`Connecting with existing Apalache server`. So the recipe never uses 8822, fails a run
whose server reports a bind or start failure or an early exit, fails a run whose log
shows it meeting a server it did not start, and never kills a process. A
`just quint verify` run by hand still uses 8822.

What stays open:

- Quint's gRPC connection is not tied to the process it spawned, and Apalache prints
  its port line before it binds. A listener that takes P after the probe and before
  the spawned server binds can answer the run and be gone before the wait after it.
  The recipe shows that Quint found no server and launched one for P, and that P was
  free before and (when the server log check passes) after; a launched server that
  reports it could not bind now fails the run under that name rather than passing the
  launch check and failing later as a missing result, but the recipe still does not
  show that the launched server bound P, or which process answered. Two runs, in one
  worktree or two, can be assigned the same P and meet through the same race.
- A server that an interrupted run leaves keeps its own port, which no later run
  probes, so nothing finds it; it is stopped by hand.
- Runs by hand all use 8822, so two `just quint verify` runs by hand are never run at
  once, in one worktree or across worktrees.

On 2026-12-08 CI split verification across jobs: the `quint-part` matrix runs each part
on its own runner through `just verify-quint-part` (installing the Quint CLI, Apalache and
the evaluator, with the same OS-assigned loopback port, server launch checks and open
limits above) and uploads its receipt, while `quint` installs the Quint CLI alone, runs no
`verify`, downloads the receipts and runs `just verify-quint-join`. Both `quint-part` and
`quint` are among the `needs` of the required `check` job.

## What would reopen this

conda-forge packaging Quint, which would move the pin into `pixi.lock` and retire
`tools/quint/`. Upstream publishing checksums for the evaluator, or an option to verify
it, which would let the evaluator's pin rest on more than one TLS download. A gate that needs `quint verify`, which
would reopen the question of Apalache's provenance only for a server the recipe did not
start; the pinned Java it also needs is in place. That has happened, and the amendment
of 2026-12-01 under Consequences answers it.

## Related pages

- [Decision 0005: A project-managed Allium binary](0005-project-managed-allium-cli.md)
- [Decision 0011: Tool manager](0011-tool-manager.md)
- [Decision 0024: A project-managed machine for Quint Studio](0024-quint-studio-machine.md)
- [Develop locally](../how-to/develop-locally.md)
- [Maintain dependencies](../how-to/maintain-dependencies.md)
