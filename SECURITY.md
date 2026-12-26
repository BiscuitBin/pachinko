# Security policy

## Reporting a vulnerability

Report suspected vulnerabilities through
[GitHub's private vulnerability reporting](https://github.com/BiscuitBin/pachinko/security/advisories/new)
on `BiscuitBin/pachinko`. Please do not open a public issue for anything you believe is
exploitable.

Include the affected commit, what you did, what happened, and what you expected. A small
program or a sequence of commands that reproduces the problem helps us investigate.

## Supported versions

Only `main` is supported. Release tags identify snapshots under the
[release process](docs/decisions/0016-release-process.md); they do not establish
supported maintenance lines. Fixes land on `main`, with no backports. The crate is
not published to crates.io.

## What is in scope

- Vulnerabilities in the `pachinko` service.
- Credential material committed to this repository.
- A tampered dependency, tool binary or GitHub Action, or a lockfile that disagrees with
  its manifest.

## Out of scope

Applications and infrastructure maintained outside this repository are outside this
policy's scope. A vulnerability originating in this service or its build tooling is
still in scope when discovered through a client.

## What this project already does

The service forbids unsafe Rust. Dependency lockfiles are committed, and `just lock-check` rejects drift between
manifests and lockfiles. Every `just check` checks licences, dependency sources and bans.
Advisory audits run weekly and on pull requests. Remote hooks and GitHub Actions are
pinned to commit SHAs, and the pre-commit gate scans for secrets with redacted output.

The [security model](docs/explanation/security-model.md) explains these controls, tool
provenance and workflow permissions, and what the service does not defend. `pachinko serve`
listens on `127.0.0.1:8080` unless told otherwise, with no authentication, no TLS and no
limit on time or connections, so anyone who can reach the address can publish and pull.
Put a proxy or a firewall in front of it before exposing it.
