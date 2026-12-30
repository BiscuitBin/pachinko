---
title: "Decision 0016: The release process"
kind: "decision"
audience: [maintainer, agent]
canonical_for: [decision_release_process]
requires: []
---

# Decision 0016: The release process

## Context

Both crates keep independent versions and stay unpublished on crates.io
([decision 0006](0006-apache-2-0.md)). Releases need reviewed tags and changelogs without
storing long-lived credentials in GitHub Actions.

## Decision

We will prepare releases one crate at a time with `cargo-release` using independent tags
(`libpachinko-v<version>` and `pachinko-v<version>`), publishing GitHub Releases only with
no registry upload and no binary assets.

```mermaid
flowchart TB
    B["cargo-release bumps one crate"] --> P["Pull request passes check and merges to main"]
    P --> T["Maintainer tags merge commit"]
    T --> V[".github/workflows/release.yml verifies tag"]
    V --> A["Maintainer approves in release environment"]
    A --> R["Workflow creates GitHub Release from CHANGELOG.md"]
```

[Maintenance](../operations/maintenance.md) documents the exact commands. We keep no
wrapper recipe so every history-changing command stays visible. Commit consolidation stays
off because it can leave placeholders literal in the commit subject.

We rejected `release-plz` because triggering CI on its release pull requests requires a
stored credential.

## Status

Accepted.

## Consequences

| Consequence | Kind |
| --- | --- |
| Releases use only GitHub's run token and require explicit maintainer approval | Good |
| A library release may update the service's dependency constraint without a service release | Neutral |
| `just semver` stays advisory until `libpachinko` 1.0 | Neutral |
| Every preparation and tagging step is run manually by the maintainer | Bad |

Before `libpachinko` 1.0, make `just semver` a required check and review the compatibility
policy. A first crates.io release requires a new decision covering credentials, metadata,
minimum Rust version, and version floors.
