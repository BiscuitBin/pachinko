---
title: "Maintain dependencies"
kind: "how-to"
audience: [maintainer, agent]
canonical_for: [dependency_maintenance]
requires: []
---

# Maintain dependencies

`renovate.json` owns the update groups ([decision 0018](../decisions/0018-renovate.md)).
Renovate lists every pending move on the **Dependency Dashboard** issue and opens a pull
request only when you approve it there. The exception is a vulnerability fix, which opens
without approval while the repository's vulnerability alerts are on. Nothing merges by
itself.

See [Configuration](../reference/configuration.md) for pins that stay in step, and
[decision 0011](../decisions/0011-tool-manager.md) for which file owns each tool.

## Pins and owners

| What moves | Who moves it | What you do |
| --- | --- | --- |
| Crates | Renovate | Read the `Cargo.lock` diff, especially any changed range in `Cargo.toml` |
| Actions, base images and hooks except `lychee` | Renovate | Read the diff |
| Rust toolchain | Renovate (`rust-toolchain.toml`, `Dockerfile` `rust` tag and digest, and `rust-version` on a minor release) | Run `just install-toolchain`, then `just clippy`; fix new lints, update the `Dockerfile`'s first comment and compare `std` items ([Maintenance](../operations/maintenance.md)) |
| `pixi` | Renovate (`pyproject.toml` floor and `.github/actions/setup/action.yml` exact version together) | Read the diff |
| Tools in `pyproject.toml` | Renovate (relocks `pixi.lock`; `cargo-nextest` also in `.config/nextest.toml`) | Read the diff |
| `tools.txt` | Renovate | Before approving, check the release has Linux and macOS archives (CI installs on Linux only), then run `just install-tools` |
| `tools-source.txt` | Renovate | Take one release at a time; run `just install-tools`, then `just check` on each, because `rustqual` is a gate |
| `biscuit-games-tooling` | Renovate | Follow [Move the tooling package](#move-the-tooling-package) |
| Allium checker | By hand, inside `biscuit-games-tooling` | Take a release of that package; Allium cannot move here on its own |
| `lychee` | By hand | Follow [Move a hook or action](#move-a-hook-or-action) |
| `requires-python` | By hand | Move it alongside the `python` pin in `pyproject.toml` |

## Lockfile commands

Read every lockfile diff before committing.

| Recipe | Effect |
| --- | --- |
| `just lock` | Relocks after a manifest edit; a new or edited range resolves to the newest version it admits, which may be newer than the one you typed |
| `just lock-upgrade` | Moves every crate (transitives included), `pixi`'s transitive packages and Python's patch release |
| `just sync` | Fetches and installs what both lockfiles name, rewriting neither |

## Add a crate

1. Add a caret range under `[workspace.dependencies]` in the root `Cargo.toml`, and add
   `workspace = true` in the member manifest.
2. Write the [decision 0007](../decisions/0007-dependency-policy.md) note beside the range
   and in the pull request.
3. Run `just lock` and read the diff.
4. Run `just sync`.
5. Run `just deny`.
6. Run `just deps-unused`; it fails on an unused crate, so add the crate with the code
   that uses it.
7. Run `just check`, then `just audit` (needs the network).

## Move a tool pin by hand

Edit the tool's line in `pyproject.toml`, run `pixi update <name>`, read the diff and
commit `pixi.lock` with the manifest.

## Move a hook or action

Replace the commit SHA and its version comment in every file that names the hook or
action. Resolve the release tag to its commit SHA:

```console
gh api repos/<owner>/<repo>/commits/<tag> --jq .sha
```

A tag reference can return the tag object's SHA, which neither hooks nor actions accept.

For `lychee`, tags start with `lychee-v`. Move the `rev`, its comment and `LYCHEE_VERSION`
in both argument lists of `.pre-commit-config.yaml` together.

## Move the tooling package

`biscuit-games-tooling` supplies the gate runner, the validators, and the version and
checksums of the Allium checker.

1. Read `biscuit-games-tooling`'s `CHANGELOG.md` for the release.
2. Edit the tag in `pyproject.toml`.
3. Run `pixi update biscuit-games-tooling`.
4. Run `just sync`, then `just install-allium`.
5. Recheck every Allium waiver ([Work with the specifications](work-with-the-specs.md)).
6. Run `just check`.

## Validate Renovate configuration

After editing `renovate.json`, run this from the repository root with no file argument
(passing a file checks it as global configuration):

```console
npx --yes --package renovate@44.181.1 -- renovate-config-validator --strict
```

Keep the package version pinned: an unpinned command can resolve a cached release too old
to read the file.
