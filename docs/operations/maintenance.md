---
title: "Maintenance"
kind: "operations"
audience: [maintainer, operator, agent]
canonical_for: [maintenance_routine]
requires: []
---

# Maintenance

[Maintain dependencies](../how-to/maintain-dependencies.md) owns how a pin moves.

## Routine

- **Weekly:** read the `audit` and `mutants` workflow runs. Neither blocks a merge, so a
  failure is easy to miss.
- **Monthly:** run `just check-links-online`, which sits outside the offline gate.
- **On a toolchain bump:** run `just clippy` first, because new lints can fail with no
  code change. Then compare the release's new stable `std` items with the `effect:`
  entries in `crates/libpachinko/clippy.toml`, ban any that reaches an effect, and add its
  fixture line ([decision 0008](../decisions/0008-std-library.md)). No check finds a
  missing one.

## Cut a release

Before the first tag, confirm the GitHub environment `release` exists with the maintainer
as required reviewer. Otherwise the first run creates it unprotected and publishes without
approval.

`cargo release` needs the network even for a dry run or a tag, because it looks up the
crates.io index although nothing is published. Ask before running it. The pinned
`cargo-release` is in `.tools/bin`, so first run `export PATH="$PWD/.tools/bin:$PATH"`.

1. On branch `release/<crate>-v<version>`, with release notes committed, run
   `cargo release patch -p <crate> --no-tag --execute`. For the first release, omit
   `patch` to release the existing `0.1.0`, and first rewrite the `Unreleased` notes,
   which still describe the removed code.
2. Merge by pull request. Never tag the branch: the workflow rejects a tag that has not
   reached `main`.
3. On updated `main`, confirm the changelog date is today's UTC date, then run
   `cargo release tag -p <crate> --execute` and `git push origin <crate>-v<version>`.
