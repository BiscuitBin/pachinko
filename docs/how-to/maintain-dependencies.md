---
title: "Maintain dependencies"
kind: "how-to"
audience: [maintainer, agent]
canonical_for: [dependency_maintenance]
requires: []
---

# Maintain dependencies

This page owns how a pin moves. [Configuration](../reference/configuration.md) lists which
pins move together.

## Crates and lockfiles

Declare third-party versions in the root `[workspace.dependencies]` and use
`workspace = true` in members.

`just lock` moves a locked dependency only when the edited range excludes the locked
version, or when the dependency is new; it then takes the newest version compatible with
the range and `rust-version`, not the one you wrote. `just lock-upgrade` moves everything
the ranges admit, plus Python's patch release.

## Renovate and tools

Validate `renovate.json` from the repository root with no file argument:

```console
npx --yes --package renovate@44.181.1 -- renovate-config-validator --strict
```

Given a path, the validator checks the file as global configuration instead. Keep the
version pinned, because `npx` may reuse a cached release too old to read the file. This
command reaches the network; the maintainer chose on 2026-10-24 to keep it out of the
`Justfile`.

Before approving a `tools.txt` bump, check that the release has a macOS archive as well
as a Linux one. Renovate resolves on crates.io, and CI installs on Linux only, so a
missing macOS archive is never caught.

`rebar3` in `tools-sha256.txt` moves by hand, because Renovate does not read that file.
This shows the newest release: its version, its notes and its sha256.

```console
gh api repos/erlang/rebar3/releases/latest --jq '.tag_name, .body, (.assets[] | select(.name == "rebar3").digest | ltrimstr("sha256:"))'
```

Put the version, the sha256 and the address into `tools-sha256.txt`, then run
`just install-tools` and `just check`.

## Hooks, actions and the tooling package

Resolve a hook or action tag to its commit with:

```console
gh api repos/<owner>/<repo>/commits/<tag> --jq .sha
```

A tag reference may return the SHA of an annotated tag object, which is not the commit.
This is needed by hand for `lychee`, which Renovate skips.

Before moving the `biscuit-games-tooling` tag in `pyproject.toml`, read that package's
`CHANGELOG.md`. After moving it, run `just lock` and `just sync`, because the old tools
stay installed until then; then run the whole `just check` before committing. The package
holds the gate runner, the docs validator, and the secret-scanner wrapper, so a new
release can fail a tree that passed, and the commit hooks do not run the whole gate.

`alliumpy` is pinned in `pyproject.toml`, hashed in `pixi.lock`, and tracked by Renovate
under the `pixi` manager ([decision 0040](../decisions/0040-alliumpy-as-the-allium-checker.md)).
After moving `alliumpy`, run `just lock`, `just sync`, and `just check`.
`just check-specs` checks every `allium-ignore` waiver automatically through
`scripts/check_specs.py` and fails if any waived code is no longer reported.
