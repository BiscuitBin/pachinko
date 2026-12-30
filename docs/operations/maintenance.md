---
title: "Maintenance"
kind: "operations"
audience: [maintainer, operator, agent]
canonical_for: [maintenance_routine]
requires: []
---

# Maintenance

Nothing runs in production. The only deployed artefact is the API reference
([Deploy to GitHub Pages](../how-to/deploy-to-github-pages.md)). No secrets are stored.

## Routine

| When | Do |
| --- | --- |
| Weekly (Mondays) | Read the `audit` run; it never blocks a merge, so failures are easy to miss. Fix an advisory by moving the crate rather than ignoring it |
| Weekly (Mondays) | Read the `mutants` run, download its `mutants` artefact, and read `outcomes.json` and the missed list ([Testing](../reference/testing.md#mutation-testing)) |
| Monthly | Review the Dependency Dashboard; run `just lock-upgrade`, then `just check`, and commit both lockfiles. Run `just check-links-online`, because the gate checks no external link. See [Maintain dependencies](../how-to/maintain-dependencies.md) for how to move a pin |
| Each Rust release | On Renovate's branch, compare newly stable `std` items in the modules covered by `effect:` entries in `crates/libpachinko/clippy.toml` with that file; ban each new effect item and add a break under `tests/fixtures/effects-violation/` ([decision 0008](../decisions/0008-std-library.md)). No recipe does this |
| Each `biscuit-games-tooling` release | Follow [Maintain dependencies](../how-to/maintain-dependencies.md) |

## Cut a release

Release one crate at a time
([decision 0016](../decisions/0016-release-process.md) gives the reasons). The steps below
show a `libpachinko` patch `0.1.1`. Substitute `pachinko` for the service. No release
exists yet: to release the current `0.1.0` first, leave out `patch`.

Before you start, put `.tools/bin` on `PATH` because neither your shell nor `pixi run`
includes `cargo-release`. Its commands query the crates.io index and need the network.

```console
export PATH="$PWD/.tools/bin:$PATH"
```

Confirm the `release` environment has a required reviewer, or anyone's tag publishes
unreviewed. This must print `required_reviewers`:

```console
gh api repos/BiscuitBin/pachinko/environments/release --jq '.protection_rules[].type'
```

Steps marked **Needs approval** each require the maintainer's separate authorisation.

1. On `main`, run `git pull --ff-only` and create branch `release/libpachinko-v0.1.1`.
   Write the release notes under `## libpachinko [Unreleased][libpachinko-unreleased]` in
   `CHANGELOG.md`, leaving the other crate's section alone, and commit. Confirm the
   worktree is clean.
2. Run `just check`, then `just semver` (advisory).
3. Dry-run `cargo release patch -p libpachinko`. Then run
   `cargo release patch -p libpachinko --no-tag --execute` to bump the crate, date its
   changelog section and commit locally without pushing. Read the whole diff, including
   the service's dependency constraint and `Cargo.lock`.
4. **Needs approval:** Push the branch, open the pull request and merge once `check`
   passes. Make no tag on the branch.
5. On `main`, run `git pull --ff-only`. Confirm the changelog heading date equals
   `date -u +%F` and the notes are not empty; if the day changed, merge a pull request
   that fixes the date, then pull again. Repeat this check if the UTC day changes before
   you push the tag. Before a first tag, review `SECURITY.md`, `CHANGELOG.md` and
   `README.md` for claims the release would make false.
6. **Needs approval:** Run `cargo release tag -p libpachinko --execute`. Confirm
   `git cat-file -t libpachinko-v0.1.1` prints `tag`, and
   `git rev-parse libpachinko-v0.1.1^{commit} HEAD` prints one commit twice.
7. **Needs approval:** Push that one tag with `git push origin libpachinko-v0.1.1`.
   [`.github/workflows/release.yml`](../../.github/workflows/release.yml) runs
   `just check` and verifies the tag, the version, that `main` contains it and the notes;
   it does not check that the date is today.
8. **Needs approval:** Approve the waiting deployment in the `release` environment so the
   workflow creates the GitHub Release. A rerun after the Release exists fails instead of
   rewriting it; check the existing Release first.
