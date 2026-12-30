---
title: "Decision 0015: The container image"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_container_image]
requires: []
---

# Decision 0015: The container image

## Context

Even before the service exposes a network surface, we want proof that the workspace
produces an executable container image without requiring Docker for local source checks.

## Decision

We will build a `linux/amd64` container image using a two-stage `Dockerfile`: the official
slim Rust image compiles the binary, and distroless `cc-debian12` runs it as `nonroot`.
Both base images are pinned by digest.

Distroless provides the C runtime a Rust binary needs with no shell, package manager, or
compiler, and Debian 12 in both stages keeps one `glibc`. CI builds and runs the image
without publishing it; `just check` stays free of Docker.

## Status

Accepted.

## Consequences

The image stays small and runs without root privileges, while contributors run `just check`
without Docker. Debugging cannot rely on an interactive shell inside the container.

Publishing or signing waits for a consumer and an image release policy, `arm64` waits for
a deployment, and a runtime needing a shell reopens the base image.
