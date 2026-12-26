---
title: "Maintenance"
kind: "operations"
audience: [maintainer, operator, agent]
canonical_for: [maintenance_routine]
requires: []
---

# Maintenance

Nothing is deployed from here. CI builds and tests the service and packs it into a
container image that it pushes nowhere, so there is no on-call; whoever runs the service
operates it ([Build the container image](../how-to/build-the-container-image.md),
[Troubleshooting](troubleshooting.md)). A release adds a tag and
a GitHub Release with no binary assets, as [Cut a release](#cut-a-release) describes. What
follows is upkeep of the pins that build and check it. The routine is the one carried from
libpawdoku at `ccdd001`, with this repository's names.

## Routine

**Weekly.** Read the week's run of the `audit` workflow. It runs `just audit` against the
RustSec advisory database every Monday, as well as on every pull request, and it is never
a required check, so a failure there blocks nothing and is easy to miss. An advisory
against a crate in `Cargo.lock` is fixed by moving that crate, not by ignoring it.

Read the week's `mutants` workflow too. Download its `mutants` artifact and inspect
`outcomes.json`, the missed-mutant list and the individual logs in `mutants.out/`.
Use [Testing](../reference/testing.md#mutation-testing) to interpret the outcomes and
[Quality philosophy](../explanation/quality-philosophy.md) to resolve survivors.
The report runs Monday at 07:00 UTC and by hand. If its mutation step takes more than
fifteen minutes, raise the workflow's thirty-minute timeout before it becomes a limit.

**Monthly.** Move the dependency pins, one kind at a time, as
[Maintain dependencies](../how-to/maintain-dependencies.md) describes. `just lock-upgrade`
moves all four lockfiles within the manifests' constraints — `Cargo.lock`
and `loadgen/Cargo.lock` within the caret ranges, `pixi.lock` beneath
the exact tool pins, and `tools/quint/package-lock.json` beneath the Quint CLI's exact
pin; run `just check` and commit all four. A tool pin itself moves in `pyproject.toml`, then
`pixi update <name>`, then `pixi.lock` is committed; the Quint CLI's moves in
`tools/quint/package.json`, then `just lock`, and the Apalache pin in
`tools/quint/apalache.txt` and the evaluator pin in `tools/quint/evaluator.txt` are
reviewed against it, since gate 2 fails until they are, as
[The Quint CLI](../how-to/maintain-dependencies.md#the-quint-cli) describes. The smolvm pin,
`tools/smolvm/smolvm.txt`, moves by hand, with this worktree's machine state purged
first, as [Moving the smolvm pin](../how-to/maintain-dependencies.md#moving-the-smolvm-pin)
describes. A line in `tools.txt` or
`tools-source.txt` moves in Renovate's pull request once approved on the dashboard, and
takes effect at the next `just install-tools`; a `tools-source.txt` line moves one release
at a time, with `just check` run on each, because rustqual is a gate. A hook `rev` or a
GitHub Action SHA moves with its version comment beside it, in Renovate's `hook revs` or
`github actions` pull request once approved; lychee's rev and `LYCHEE_VERSION` move by
hand.

**Monthly.** Run `just check-links-online`. It is not part of the gate because it needs
the network, so external links rot silently until someone looks.

**Per toolchain release.** Renovate's `rust toolchain` pull request moves `channel` in
`rust-toolchain.toml`, the `Dockerfile`'s build-stage `rust` tag and, on a minor release
only, `rust-version` in the root and loadgen `Cargo.toml`; all of them take their versions
from the `rust` image's `-slim-bookworm` tags, so the toolchain waits for its image. On
that branch run `just install-toolchain`, then `just clippy` before anything else:
clippy's lint set moves with the release, and a lint that is new under `-D warnings`
fails the gate with no change to the code. `just check` follows.

**Per Allium release.** The checker's version and its checksums live in the
`biscuit-games-tooling` package, not here; moving that package's pin in `pyproject.toml`
moves the checker, and `just install-allium` installs it, as
[Moving the Allium binary](../how-to/maintain-dependencies.md#moving-the-allium-binary)
describes. A moved checker re-verifies every module under `docs/specs/`. The modules carry
one waiver today, `allium.externalEntity.missingSourceHint` on `external entity Consumer`
in `pachinko.allium`; it, and any waiver added later, is valid only against the version it
was verified on, so each is checked again.

Renovate lists the pending moves for these pins on its dependency dashboard, and each
pull request opens only when it is approved there, except a vulnerability fix, which
opens unasked once vulnerability alerts are enabled. Nothing merges on its own. What no
rule moves, lychee's `LYCHEE_VERSION` beside its rev, the allium checksums inside the
tooling package and `requires-python` beside the `python` pin, still moves by hand as
[Maintain dependencies](../how-to/maintain-dependencies.md#what-the-updater-proposes-and-what-stays-manual)
describes.

## Cut a release

[Decision 0016](../decisions/0016-release-process.md)
records the mechanism; `CHANGELOG.md` owns the release notes. The crate does not go to
crates.io, and the GitHub Release has no binary assets. Only `main` is supported, with
no backports, as [SECURITY.md](../../SECURITY.md) states.

Before the workflow merges, separately authorize creation of the GitHub environment
`release`, with the maintainer as its one required reviewer. Read its protection rules
back and record them in the pull request. Without this, GitHub would create an
unprotected environment on the first run. No real release is authorized by implementing
the release process.

The following example prepares a patch. Choose the next version deliberately. For the
first release the maintainer may instead tag the existing 0.1.0 without a bump; omit
`patch` during preparation.

1. Locally update `main` with `git pull --ff-only` and create
   `release/pachinko-v0.1.1`. Write the release notes under
   `## pachinko [Unreleased][pachinko-unreleased]`.
   Commit the notes locally with `git add CHANGELOG.md` and
   `git commit -m "Prepare pachinko release notes"`. Confirm `git status --short`
   prints nothing before continuing: cargo-release requires a clean worktree.
2. Run `just check`.
3. Run `cargo release patch -p pachinko` for the dry run. Then run
   `cargo release patch -p pachinko --no-tag --execute`. This bumps the
   crate, rewrites its changelog section and commits locally; it does not publish
   or push. Both commands look up the crates.io index even with publishing disabled,
   so release preparation needs the network. Review the whole diff, the lockfile
   included. No test names a version, and `loadgen/Cargo.lock` does not name
   `pachinko`, so neither changes with a bump.
4. Separately authorize the branch push and opening the pull request. Merge only after
   the required `check` passes. The release commit must reach main through that pull
   request. No tag is made on the release branch.
5. Locally switch to `main` and run `git pull --ff-only`. Compare `date -u +%F` with
   the date in `## pachinko [0.1.1][pachinko-0.1.1] - YYYY-MM-DD`. It must be today's
   UTC date, and the notes must be non-empty. If the day changed, merge a one-line
   re-dating pull request first, then pull main again. Repeat this check if the UTC
   day changes before the tag push. Before the first tag, review `SECURITY.md`, the
   changelog and the README for claims the release would make false.
6. Separately authorize the real local tag. Run
   `cargo release tag -p pachinko --execute` on the updated main merge commit; like
   step 3's commands, it looks up the crates.io index, so it needs the network.
   Confirm `git cat-file -t pachinko-v0.1.1` prints `tag` and
   `git rev-parse pachinko-v0.1.1^{commit} HEAD` prints the same commit twice.
7. Separately authorize `git push origin pachinko-v0.1.1`. Push that one tag.
   CI's read-only verify job runs setup, installs Allium, runs `just check`, and
   checks the tag's commit, crate version, ancestry on main and changelog section.
   The date guard accepts any correctly shaped date so reruns work on later days;
   the local check above is what enforces the UTC push day.
8. Review the waiting deployment in the `release` environment. Approving that
   deployment is a separate authorization to create the GitHub Release. The privileged
   job runs no setup or build tools, fetches the tag again, refuses a changed commit,
   and creates the Release from the changelog section with `--verify-tag`.
   A rerun after a Release already exists fails rather than rewriting it silently;
   inspect the existing Release before choosing any further action.

## Secrets

None are stored, and there is nothing to rotate. Continuous integration uses the token
GitHub mints for each run and discards with it; the release workflow's `contents: write` comes from that token too. The crate is
`publish = false`, so there is no registry token either.

## Related pages

- [Maintain dependencies](../how-to/maintain-dependencies.md)
- [Troubleshooting](troubleshooting.md)
- [Security model](../explanation/security-model.md)
