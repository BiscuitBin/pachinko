---
title: "Decision 0014: Service runtime deferred"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_service_runtime_deferred]
requires: []
---

# Decision 0014: Service runtime deferred

## Status

Superseded by [decision 0019](0019-service-runtime-tokio-and-http.md).

## Context

When the workspace started, the specification named no service surface. Choosing an async
runtime or network stack early would have guessed at unproven requirements.

## Decision

We chose no async runtime, transport, or HTTP stack until a specification named a surface.
Once it did, [decision 0019](0019-service-runtime-tokio-and-http.md) selected the service
runtime.

## Consequences

The service stayed a minimal binary until the domain specification landed. The effects
boundary kept every future runtime out of `libpachinko`.
