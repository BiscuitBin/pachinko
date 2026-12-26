---
title: "Purpose and scope"
kind: "project"
audience: [user, contributor, maintainer, agent]
canonical_for: [project_purpose, project_non_goals]
requires: []
---

# Purpose and scope

This repository holds `pachinko`, a small in-memory work queue served over HTTP/JSON. It
is one binary crate, licensed Apache-2.0 and `publish = false`
([decision 0037](../decisions/0037-one-crate-one-queue.md)). The toolchain,
the gates, the handbook, the agent contract, the CI and the Allium tooling were carried
from libpawdoku at `ccdd001`, so that the specification and the code arrived in a
repository that was already green.

## What it does

`pachinko serve` holds one queue of pockets in memory and serves it as an HTTP/1.1 JSON
API ([HTTP API](../reference/http-api.md)). Publishers publish keyed, ranked records into
pockets, each pocket holding one record per key with a higher rank superseding in place;
a consumer leases one pocket at a time, pulls its oldest records in bounded batches and
acks, nacks, renews or releases them under the lease; a lease that lapses returns its
pocket to the queue, and superseded records and dead letters decay after their TTLs.
Everything else in the repository holds the code to one
standard: the full Rust gate, coverage, the specification checks, the Quint model and the
handbook's checks.

What the queue does is stated first in `docs/specs/`, one rule at a time, and
built second ([decision 0002](../decisions/0002-specs-are-the-source-of-truth.md)); see
[Specifications](../explanation/specifications.md). Today `docs/specs/` holds one
module, `pachinko.allium`, which specifies the domain, and the code
implements it. A behaviour that no module states is not the queue's yet, however obvious
it looks; the module's open questions mark the decisions no code may answer yet.

## What it deliberately does not do

- **No answer to an open question.** Who reads the superseded and dead-letter queues
  and whether a new pocket jumps the queue, the two open questions in the root module,
  are answered by the maintainer and by no code yet: each stays an open question until
  `.scratch/tickets/T39-decide-q2-q6.md` lands it.
  [Terminology](terminology.md) holds the domain's words.
- **No persistence, authentication or TLS.** The queue lives in the service's memory and
  is lost when it stops; the HTTP surface is unauthenticated and binds loopback by
  default ([decision 0019](../decisions/0019-service-runtime-tokio-and-http.md);
  [Security model](../explanation/security-model.md)).
- **No limits of its own on time or connections.** A proxy, or whatever starts the
  process, supplies request timeouts, connection limits and a deadline for shutdown
  ([decision 0037](../decisions/0037-one-crate-one-queue.md)).
- **No publishing to a registry.** The crate is `publish = false`, nothing is deployed,
  and the container
  image is built in CI and pushed nowhere
  ([decision 0015](../decisions/0015-container-image.md)). The release process tags the
  crate and cuts a GitHub Release with no binary assets
  ([decision 0016](../decisions/0016-release-process.md)).
- **No library.** Nothing here is meant to be linked into another program. A client speaks
  HTTP.

## Who it is for

Publishers and consumers that speak HTTP to the service, those who run it, and the people
and agents who change it. The repository's readers are contributors, maintainers and agents
working to the
[agent contract](../reference/agent-contract.md); none of them re-decides a behaviour the
specifications state.

## Related pages

- [Repository map](repository-map.md)
- [Terminology](terminology.md)
- [Architecture](../explanation/architecture.md)
- [Specifications](../explanation/specifications.md)
