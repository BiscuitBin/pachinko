---
title: "Decision 0040: Use alliumpy as the Allium checker"
kind: "decision"
audience: [maintainer, agent]
canonical_for: [decision_alliumpy_checker]
requires: []
---

# Decision 0040: Use alliumpy as the Allium checker

## Status

Accepted. Supersedes [decision 0005](0005-project-managed-allium-cli.md).

## Context

Under [decision 0005](0005-project-managed-allium-cli.md), `biscuit-games-tooling` pinned
and downloaded the prebuilt Allium binary into `.tools/bin`. No lockfile named that binary,
so `just lock-check` could not verify it. Every worktree and CI job had to run a separate
network step to fetch it, and maintainers had to compute platform checksums by hand for
each Allium bump.

The `alliumpy` wheel packages the upstream Allium checker (`allium`), a combined gate
command (`alliumpy gate`), and a Python API (`alliumpy.check` and `alliumpy.analyse`) in
one PyPI distribution. Pinning it in `pyproject.toml` lets `pixi.lock` hash it with the
rest of the tool environment.

## Decision

We will pin `alliumpy` in [`pyproject.toml`](../../pyproject.toml) and lock it in
`pixi.lock`, removing the separate `.tools/bin/allium` download and the `install-allium`
and `analyse-specs` recipes.

- `just check-specs` runs `alliumpy gate --fail-on info --fail-on-findings` on
  `docs/specs/`, using `--format github` when `GITHUB_ACTIONS` is `true` and `text`
  otherwise. Both flags are mandatory because the default gate ignores info diagnostics
  and analysis findings.
- `just check-specs` then runs [`scripts/check_specs.py`](../../scripts/check_specs.py).
  The script rejects malformed waivers, waivers without a reason comment, and stale
  waivers by blanking one directive at a time in a temporary copy of `docs/specs/` and
  requiring `alliumpy.check` or `alliumpy.analyse` to report every waived code on the
  next line. It also checks every `config.name` and `alias/config.name` reference against
  `allium model`, closing the upstream checker's config-reference blind spots.
- The `check-specs` hook in [`.pre-commit-config.yaml`](../../.pre-commit-config.yaml)
  runs `pixi run --frozen just check-specs`, so gate flags live only in
  [`Justfile`](../../Justfile).
- `just plan-spec` and `just model-spec` call `.pixi/envs/default/bin/allium` by path.

## Consequences

| Consequence | Kind |
| --- | --- |
| `pixi.lock` hashes the Allium checker, `just lock-check` covers it, and Renovate tracks it under `pixi` | Good |
| `just initialize` and CI drop a separate network download step, and manual checksum updates end | Good |
| `just check-specs` runs `check` and `analyse` together, emits GitHub annotations in CI, catches stale waivers, and checks config references | Good |
| `alliumpy`'s Python API does not return the parsed domain model yet, so `scripts/check_specs.py` calls `allium model` as a subprocess | Neutral |
| The `alliumpy` wheel brings Typer, Pydantic, and their dependencies into the pixi tool environment | Bad |

Revisit if `alliumpy` stops publishing wheels for `linux-64` or `osx-arm64`, or if its
Python API exposes the parsed domain model directly.
