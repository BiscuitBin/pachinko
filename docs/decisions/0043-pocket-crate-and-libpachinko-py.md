---
title: "Decision 0043: A crate for one pocket, and one Python package for pocket and board"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_pocket_crate_and_libpachinko_py]
requires: []
---

# Decision 0043: A crate for one pocket, and one Python package for pocket and board

## Status

Accepted. Ruled by the maintainer on 2027-01-01. Extends
[decision 0001](0001-library-and-service.md) and
[decision 0041](0041-record-queue-crate-and-python-bindings.md).

## Context

A spike ([report](../../.scratch/research/pocket-and-pocket-queue/README.md)) split the
domain into four parts: the board, its leases, the pocket queue and the pocket. A pocket
knows no lease, no consumer and no clock, so it can be specified, built and tested on its
own, as the record queue inside it already is. The maintainer wants the same for the
pocket, with a Python interface to try it out.

## Decision

We will give one pocket its own crate, and keep everything around the pockets in
`libpachinko`.

```mermaid
flowchart LR
    Y["libpachinko-py (Python)"] -->|"Pocket"| P["pocket"]
    Y -->|"Board"| L["libpachinko"]
    S["pachinko (service)"] --> L
    L --> P
    P --> R["record-queue"]
    Q["record-queue-py (Python)"] --> R
```

| Crate | Holds |
| --- | --- |
| `pocket` | One pocket: its key, its place in line and its record queue. It performs no effect and has no effect trait |
| `libpachinko` | The board crate, with `Board` as its main type: the leases, the pocket queue, and the effect traits with their fakes ([decision 0003](0003-effects-behind-traits.md)) |
| `libpachinko-py` | One Python package for both: `Pocket` first, then `Board` as it is built |
| `record-queue`, `record-queue-py` | As decision 0041 has them. `record-queue-py` stays a package of its own |

- The pocket queue is private to `libpachinko`. It only indexes the positions on the
  pockets.
- No crate is called "board".
- `pocket` is held to the same gates as `record-queue`. `scripts/check_manifests.py`
  refuses a dependency against the arrows.
- `pocket` will derive its error enum with `thiserror`. `record-queue` keeps its
  hand-written one ([decision 0039](0039-rules-live-in-checks.md)).

`pocket` is a stub so far, and `libpachinko-py` does not exist yet. Each crate takes a
dependency only when its code uses it.

## Consequences

| Consequence | Kind |
| --- | --- |
| A pocket can be tested without a lease, a consumer or a clock | Good |
| One Python package covers the domain as it grows | Good |
| A change to what a pocket answers can touch `pocket`, `libpachinko` and `libpachinko-py` together | Bad |
| Root `clippy.toml` changes must be mirrored in `crates/pocket/clippy.toml` too | Neutral |
| Releases of `pocket` wait until it is added to `.github/workflows/release.yml` | Neutral |

Revisit if the pocket queue needs a caller outside `libpachinko`.
