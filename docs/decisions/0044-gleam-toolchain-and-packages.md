---
title: "Decision 0044: The Gleam toolchain, packages and gates"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_gleam_toolchain_and_packages]
requires: []
---

# Decision 0044: The Gleam toolchain, packages and gates

## Status

Accepted on the branch `feature/gleam-service`, which does not go into `main`. The
number `0044` belongs to that branch: `main` may give it to another record, and this one
then takes a new number here. The maintainer asked for the Gleam service on 2027-01-02. The
Oracle decided what is marked with a ruling below
([rulings](../../.scratch/gleam-service/ORACLE.md)), and the maintainer can overturn it.

## Context

A second implementation of the service runs on the BEAM. It follows the same
specifications and the same [HTTP API](../reference/http-api.md), and stands beside the
Rust workspace. It needs a compiler, Erlang/OTP and Hex packages, as strictly pinned as the
rest ([decision 0011](0011-tool-manager.md)). Gleam 1.19 has no locked mode: it rewrites a
stale `manifest.toml` and fetches a missing package, and exits 0.

## Decision

We will build the Gleam service in `gleam/`, as the package and OTP application `pachinko`
(ruling O11), with tools from the default `pixi` environment.

| Part | Choice |
| --- | --- |
| Tools | `gleam` and `erlang`, exact pins in `pyproject.toml`. Neither brings a Rust compiler on either platform, so they need no environment of their own |
| Packages | A range and a reason in `gleam/gleam.toml`; the exact version and checksum in `gleam/manifest.toml` |
| Gates | Format, manifest, build, lint and test, in `just check`. Format and manifest are also hooks, so CI runs them in `lint` (ruling O20) |
| Coverage | `just gleam-coverage` reports it. It has no floor and stands outside the gate (ruling O10) |

| Package | Licence | Why |
| --- | --- | --- |
| `gleam_stdlib` | Apache-2.0 | Core types, collections, base64, UTF-8 |
| `gleam_erlang` | Apache-2.0 | Processes, monitors, timers, selective receive |
| `gleam_otp` | Apache-2.0 | Supervisors and actors |
| `gleam_http` | Apache-2.0 | Types for a request, a reply and a header |
| `cowboy`, `ranch`, `cowlib` | ISC | The HTTP/1.1 server, its listener and its parser (ruling O48) |
| `gleam_json` | Apache-2.0 | Encodes JSON. OTP's `json` module decodes the strict requests (ruling O13) |
| `argv` | Apache-2.0 | Command-line arguments |
| `gleeunit` (development) | Apache-2.0 | Runs the tests |
| `qcheck` (development) | Apache-2.0 and MIT | Property tests |
| `glinter` (development) | MIT | The linter |

**No locked mode.** `scripts/check_gleam_manifest.py` compares `gleam.toml`,
`manifest.toml` and the fetched packages before each recipe that needs them. A difference
fails and names `just sync` or the relock. Each recipe also fails if the file changed.

**The HTTP server.** `mist`, written in Gleam, was built in first and broke promises of the
[HTTP API](../reference/http-api.md): it ran an unread request body as the next request,
dropped duplicate headers, lost the reason why a port could not be opened, and could not
stop accepting while requests drain. `cowboy` passed each of these tests (ruling O48). Our
Erlang in front of it opens the listener, passes requests and replies on, and turns a crash
into `503` (ruling O51). Routes and rules are in Gleam. The listener is a child of our own
supervisor (ruling O49), so it ends with the service and leaves nothing behind.

**`rebar3`.** These three packages have no `gleam.toml`, so Gleam calls a program named
`rebar3` to build them. That is the standard path, and
[Gleam's install pages](https://gleam.run/install/) name `rebar3` beside Erlang. conda-forge
has no `rebar3`. `just install-tools` downloads the release that `tools-sha256.txt` pins,
and refuses it if its sha256 differs. Each recipe that runs Gleam checks the sha256 again.
The recipes also keep `rebar3` from the network, and from the global configuration of
whoever runs them. `BiscuitBin/knarr` does the same. The maintainer allowed the download on 2027-01-02.
Before that, a small script of our own stood in for `rebar3`.

**Logs.** The service will log through OTP's `logger` and a small Erlang module. The
package `logging` was tried and not chosen: it writes to standard output and has no `trace`
level, and the [configuration](../reference/configuration.md) asks for standard error and
`trace`.

**Start.** The OTP application has no start module, so it takes no port by itself when a
test or `glinter` loads it. `pachinko.main` starts the top-level supervisor with a host and
a port, and so does a test, with port `0`.

**Effects.** The Gleam code keeps the purpose of
[decision 0003](0003-effects-behind-traits.md) without traits. The clock, randomness and
timers are passed in as functions, and a test passes a fake. The socket is real in tests, on
port `0` of the loopback address.

## Consequences

| Consequence | Kind |
| --- | --- |
| One environment and one `just check` cover Rust, Python and Gleam | Good |
| A gate neither fetches a package nor rewrites `manifest.toml` | Good |
| Every contributor downloads Erlang, also for work on the Rust crates | Bad |
| `rebar3` and its security fixes are moved by hand, because Renovate does not read its pin | Bad |
| `cowboy` and its two packages are about 40,600 lines of Erlang that Gleam cannot check, and our Erlang in front of them has only its tests | Bad |
| Without a floor, no gate notices Gleam code that no test runs | Bad |

Revisit the guards if Gleam gains a locked mode, and the download if conda-forge gains
`rebar3`.
