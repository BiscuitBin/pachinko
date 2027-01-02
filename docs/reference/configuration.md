---
title: "Configuration"
kind: "reference"
audience: [contributor, maintainer, operator, agent]
canonical_for: [configuration_reference]
requires: []
---

# Configuration

## Service flags

> **Design, not yet built.** The [specification](../specs/pachinko.allium) wins where
> they differ.

Flags are the only configuration: `pachinko serve` reads no file and no environment
variable, `RUST_LOG` included.

| Flag | Default | Minimum | Sets |
| --- | --- | --- | --- |
| `--listen` | `127.0.0.1:8080` | | Bind address; port `0` picks a free port |
| `--lease-ttl-ms` | `300000` | `0` | Lease life after claim, pull, ack, nack or renew |
| `--max-consecutive-expiries` | `3` | `1` | Lapses that park a pocket, with no ack, nack, release or revival between them |
| `--max-pull-batch` | `100` | `1` | Most records one pull hands out |
| `--discard-ttl-ms` | `43200000` | `0` | Discard lifetime after it is shed |
| `--dead-letter-ttl-ms` | `43200000` | `0` | Dead letter lifetime after its lease ends |
| `--max-batch-rows` | `1000` | `1` | Rows in one `POST /records` |
| `--max-payload-bytes` | `1048576` | `1` | One decoded payload |
| `--max-body-bytes` | `16777216` | Formula below | One request body |
| `--request-timeout-ms` | `30000` | `1` | Handler run time before `408` |
| `--shutdown-grace-ms` | `5000` | `0` | Each of shutdown's two waits; at `0` the first is skipped and the second is 1 second |
| `--sweep-ms` | `1000` | `1` | Pause between ticks; one tick applies the lapses and decays that are due |
| `--log-level` | `info` | | `error`, `warn`, `info`, `debug` or `trace`, lower case; requests log at `debug` |

- `--max-body-bytes` must be at least `ceil(max_payload_bytes / 3) * 4 + 90` (1,398,194
  with the default payload limit).
- `serve` prints `listening on <address>` to standard output once bound and writes logs
  to standard error. A repeated flag takes its last value.
- The [specification](../specs/pachinko.allium) owns the five queue defaults;
  [decision 0019](../decisions/0019-service-runtime-tokio-and-http.md) compares the batch
  limits with other queues.

Start failures exit `1` on standard error:

| Cause | Message starts |
| --- | --- |
| Unknown flag, missing or bad value, overflow, service limit below minimum | `pachinko: usage:` naming the flag |
| Any of the five specification values below minimum, negatives included | `pachinko: invalid configuration:` listing broken bounds in [specification](../specs/pachinko.allium) order |
| Address in use, a wall clock before the Unix epoch, or no system randomness | `pachinko:` and the cause |

## Developer settings

Config files explain their own keys in comments. Renovate moves most pins; see
[Maintain dependencies](../how-to/maintain-dependencies.md),
[decision 0007](../decisions/0007-dependency-policy.md) (no `.cargo/config.toml`) and
[decision 0011](../decisions/0011-tool-manager.md) (pixi and rustup).

| Pin or setting | Edit | Keep in step |
| --- | --- | --- |
| Rust toolchain | `rust-toolchain.toml` | `Cargo.toml` (`rust-version`), `Dockerfile` (`FROM rust:`) |
| pixi | `pyproject.toml` (`requires-pixi`, floor) | `.github/actions/setup/action.yml` (`pixi-version`, exact; checked by `check-pins`) |
| Tools and Python | `pyproject.toml` | `pixi.lock`; `.config/nextest.toml` (checked by `check-pins`) |
| Tools conda-forge lacks | `tools.txt` (binary), `tools-source.txt` (may compile) or `tools-sha256.txt` (one file and its sha256) | None |
| Allium checker | `pyproject.toml` (`alliumpy` pin) | `pixi.lock` |
| Gleam and Erlang | `pyproject.toml` (exact; checked by `_gleam-env`) | `pixi.lock`; `gleam` in `gleam/gleam.toml` (floor) |
| Hex packages | `gleam/gleam.toml` (range and reason), then `pixi run --frozen gleam deps download` in `gleam/`, or `gleam deps update NAME` if the range excludes the locked version | `gleam/manifest.toml`, the exact pin (checked by `gleam-manifest-check`) |
| Crates | `Cargo.toml` (bare `x.y.z` + rationale comment; checked by `dependency-policy`) | `Cargo.lock` |
| Hooks | `.pre-commit-config.yaml` (`rev`) | `.pre-commit-fix.yaml` (markdownlint), `LYCHEE_VERSION` (checked by `check-pins`) |
| Actions and base images | 40-hex SHA or digest where used | `# v...` version comment (actions checked by `check-pins`) or tag |
| Clippy settings | `clippy.toml` | `clippy.toml` in `crates/libpachinko`, `crates/pocket` and `crates/record-queue`, line for line, or gate 8 fails |
| Workspace lints | `Cargo.toml` (`[workspace.lints]`) | `Cargo.toml` in `crates/record-queue-py` and `crates/libpachinko-py` (each differs only on `unsafe_code = "deny"`) |
| Complexity, nesting, length and parameter limits | `clippy.toml` | `rustqual.toml`, and `clippy.toml` in `crates/libpachinko`, `crates/pocket` and `crates/record-queue` |
| Coverage floor | `Justfile` (`coverage_floor`) | None; never lower it |
| Gate list | `pyproject.toml` (`recipes`) | `.github/workflows/ci.yml` |

Neither crate reads environment variables. These variables change what a developer gets:

| Variable | Effect |
| --- | --- |
| `RUSTUP_TOOLCHAIN` | Outranks the pin; gate 1 refuses it |
| `CARGO_HOME` | Where gate 1 expects rustup's `cargo`; default `~/.cargo` |
| `INSTA_UPDATE` | Recipes set it; outside one, a mismatch may write a pending file |
| `RUSTFLAGS` | A lint cap makes gate 8 fail |

- `Justfile` recipes put `.pixi/envs/default/bin`, then `.tools/bin` first on `PATH`.
  Your shell does not, so use a recipe, `pixi run --frozen` for a tool in `.pixi`, or the
  path `.tools/bin/<tool>`.
- `_typos.toml` is the only typos config; `[tool.typos]` is ignored.
- A figure from a specification's `config` block appears once in code as a constant of
  the same name with a test; new figures belong in the specification first.
