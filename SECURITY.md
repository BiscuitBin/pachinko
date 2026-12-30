# Security policy

## Reporting a vulnerability

Report suspected vulnerabilities privately through
[GitHub's private vulnerability reporting](https://github.com/BiscuitBin/pachinko/security/advisories/new),
not in a public issue. Include the affected commit, reproduction steps, and expected
behaviour.

## Supported versions

Only `main` is supported. Fixes are not backported, and a release tag does not change
that.

## Scope

In scope:

- Vulnerabilities in `libpachinko` or `pachinko`.
- Credentials committed to this repository.
- A tampered dependency, tool binary, GitHub Action, or lockfile.

See the [security model](docs/explanation/security-model.md) for exposure and build
limits.
