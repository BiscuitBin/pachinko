---
title: "Decision 0013: The API reference on GitHub Pages"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_api_reference_on_pages]
requires: []
---

# Decision 0013: The API reference on GitHub Pages

## Context

Both crates stay unpublished on crates.io ([decision 0006](0006-apache-2-0.md)), so
docs.rs hosts nothing. Readers need a hosted rustdoc reference without building a second
documentation site for the handbook.

## Decision

We will publish rustdoc for both crates to GitHub Pages on every push to `main`, built by
`just site` and deployed by `.github/workflows/pages.yml`. The handbook stays on GitHub.

The workflow guards `main` three times: an `if` condition on the deploy job, a concurrency
group per ref, and the `github-pages` environment branch rule. Because every push to
`main` publishes, pushing to `main` or running the workflow by hand from `main` is a
deployment requiring authorisation.

We rejected a handbook site generator because it adds a second build, and publishing on
release only because readers would have nothing to read until then.

## Status

Accepted.

## Consequences

| Consequence | Kind |
| --- | --- |
| The hosted site tracks `main` and never labels itself as unreleased | Bad |
| `just site` lists crates by hand, so a new crate requires editing the recipe | Bad |
| The environment branch rule lives in GitHub settings where no gate reads it | Bad |

Revisit if a crate is published to crates.io or its API reference must stay private.
