---
title: "Security model"
kind: "explanation"
audience: [user, contributor, maintainer, operator, agent]
canonical_for: [security_model]
requires: []
---

# Security model

Today `pachinko` has no network listener, serves nothing and stores nothing. See
[SECURITY.md](../../SECURITY.md) for reporting, scope and supported versions.

## The network surface

> **Design, not yet built.** The [specification](../specs/pachinko.allium) wins where they
> differ.

The service binds loopback by default
([decision 0019](../decisions/0019-service-runtime-tokio-and-http.md)).

| Exposed | Required in front |
| --- | --- |
| No authentication, TLS or rate limit; any reachable caller can publish, pull or use any consumer id | Proxy or firewall for authentication, TLS and rate limits |
| Clients sending one consumer id share its lease undetected ([decision 0027](../decisions/0027-no-joining.md)); lease ids are not secrets ([decision 0025](../decisions/0025-caller-contract.md)) | Distinct consumer ids and network isolation |
| Payloads and trace context are unchecked caller claims ([decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)) | Consumers treating both as untrusted |

Superseded and nacked payloads stay in memory for 12 hours by default, or until the queue
must reclaim their space.

### Request-shape limits

Request limits bound shape, never capacity; see
[Configuration](../reference/configuration.md), [HTTP API](../reference/http-api.md) and
[decision 0033](../decisions/0033-distributed-tracing-context-propagation.md).

Memory is unbounded. A publisher inside every request limit can grow memory without end,
because the queue never refuses a publish for capacity and never removes a live record to
make room. The deployment must bound memory.

The service bounds handler run time only. Silent connections, slow request heads and open
connections stay uncapped, so a proxy or firewall must add connection limits and header
or idle timeouts. That gap is open.

## Workflow permissions

| Workflow and job | Token permissions | Runs repository code |
| --- | --- | --- |
| `ci.yml` (`image`, `lint`, `semver`), `audit.yml`, `mutants.yml` | `contents: read` | Yes |
| `ci.yml` (`check`) | `contents: read`, `actions: read` | Yes (`actions: read` is used only by the final step to poll sibling jobs in the same attempt; [decision 0041](../decisions/0041-parallel-ci-check-watchers.md)) |
| `pages.yml` build | `contents: read` | Yes |
| `pages.yml` deploy (`main` only) | `contents: read`, `pages: write`, `id-token: write` | No, and no checkout ([decision 0013](../decisions/0013-api-reference-on-github-pages.md)) |
| `release.yml` default | None | No |
| `release.yml` verify | `contents: read` | Yes (`just check`) |
| `release.yml` publish (`release` environment) | `contents: write` | Checks out verified commit; no build tool ([decision 0016](../decisions/0016-release-process.md)) |

Besides `actions/checkout` (which receives the default token and does not keep it because
`persist-credentials: false`), the `check` job passes its token only to the `install-tools`
cache-miss step and to its final `scripts/wait_ci_jobs.py` step; no other CI job receives
`actions: read`. The release publish job fetches the tag again and refuses to publish if it
moved since `verify` ran.

## Supply chain and build limits

- Development dependencies skip licence, ban, source and advisory checks
  ([`deny.toml`](../../deny.toml); lockfiles in
  [decision 0007](../decisions/0007-dependency-policy.md)).
- Binaries in [`tools.txt`](../../tools.txt) pin versions with no checksum or signature
  check beyond download transport. `alliumpy` is pinned in
  [`pyproject.toml`](../../pyproject.toml) and hashed in `pixi.lock`
  ([decision 0040](../decisions/0040-alliumpy-as-the-allium-checker.md)).
- `rustqual` builds from crates.io source, or takes a signed prebuilt binary, with the
  GitHub token unset ([decision 0012](../decisions/0012-metrics-gate.md)).
- `just effects` misses unlisted crates or standard-library items, and unbuilt targets or
  features ([Architecture](architecture.md),
  [decision 0008](../decisions/0008-std-library.md)).

Mend's Renovate app is the one external party with write access across the organisation
([decision 0018](../decisions/0018-renovate.md)). [`renovate.json`](../../renovate.json)
sets `automerge` to `false`, and updates wait for dashboard approval except vulnerability
fixes.

Five controls rest on GitHub settings that no file here proves:

| Setting | What it must be | Why it matters |
| --- | --- | --- |
| Renovate installation | Reads administration, Dependabot alerts, metadata, packages and members; writes checks, contents, commit statuses, issues, pull requests and workflows | Gives Renovate write access across the whole organisation |
| Branch protection on `main` | Requires a green `check` from GitHub Actions, with no review | Because `main` requires no review, `automerge` must stay off |
| `release` environment | Requires a reviewer before publishing | Prevents a tag push from publishing without approval |
| `github-pages` environment | Lets only `main` deploy | Limits which branch can use the deploy job's write permissions |
| Pages source | GitHub Actions | Otherwise the deploy step fails |
