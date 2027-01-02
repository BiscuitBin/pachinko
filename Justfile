set positional-arguments := true
set shell := ["sh", "-eu", "-c"]

# pixi owns every tool binary and the Python environment (.pixi/envs/default;
# pyproject.toml is the manifest, pixi.lock the pin). Tools conda-forge lacks
# (tools.txt, tools-source.txt for those with no release binary, and
# tools-sha256.txt for those cargo-binstall cannot fetch) live in .tools/bin. Every recipe, and every hook that runs through a recipe, sees both
# first; cargo finds cargo-nextest and friends on PATH by name. Neither
# directory holds a cargo, so rustup's proxy stays first for the compiler
# (check-toolchain proves it).
export PATH := justfile_directory() / ".pixi" / "envs" / "default" / "bin" + ":" + justfile_directory() / ".tools" / "bin" + ":" + env("PATH")
# rebar3 would read the global configuration of whoever runs it, and fetch the
# plugins that it names. It finds none in this folder, and does not use the network.
export REBAR_GLOBAL_CONFIG_DIR := justfile_directory() / ".tools" / "rebar3"
export REBAR_CACHE_DIR := justfile_directory() / ".tools" / "rebar3"
export REBAR_OFFLINE := "1"
export REBAR_PROFILE := ""
# PyO3 build scripts and Python recipes resolve the interpreter from the
# worktree's pixi environment so builds never pick up a stray system Python.
export PYO3_PYTHON := justfile_directory() / ".pixi" / "envs" / "default" / "bin" / "python"
pixi_lib := justfile_directory() / ".pixi" / "envs" / "default" / "lib"

# Line-coverage floor over crates/*/src/**. Lower the complexity, not the
# number.
coverage_floor := "90"

# The PyO3 crates. Each has its own pyproject.toml, and every check runs on each
# with that file.
py_packages := "record-queue-py libpachinko-py"

[group('setup')]
[doc('List all available recipes')]
default:
    @just --list

# ------------------------------------------------------------------ setup ---

# Every recipe that calls a tool from the pixi environment depends on this, so a
# fresh worktree names the recipe to run instead of a bare `command not found`.
# Each script there holds the worktree's own path, so a moved or renamed worktree
# breaks them all, and pixi refuses to repair an environment in place.
[private]
_env:
    #!/bin/sh
    set -eu
    script=.pixi/envs/default/bin/bg-project-check
    if [ ! -f "$script" ]; then
        printf '%s\n' 'this worktree has no tools yet; run just initialize' >&2
        exit 2
    elif ! head -n 2 "$script" | grep -qF -e "$(pwd -P)/" -e "$PWD/"; then
        printf '%s\n' 'this worktree was moved, which breaks its tools; delete .pixi, then run just initialize' >&2
        exit 2
    fi

# One explicit first-run command. Never stages, commits, tags, or pushes.
[group('setup')]
[group('network')]
[doc('Set up clone or worktree; installs hooks in primary checkout only')]
initialize:
    sh scripts/initialize.sh

# The pin in rust-toolchain.toml is honoured only by rustup's cargo proxy. A
# cargo from pixi, Homebrew or a distribution ignores the file and builds with
# whatever it is, so the gate refuses it before anything else runs. The active
# toolchain must then be the pin, selected by that file: RUSTUP_TOOLCHAIN or a
# rustup override outranks it, so either is refused too.
[group('gate')]
[doc('Verify cargo is rustup proxy on the pinned toolchain')]
check-toolchain:
    command -v rustup >/dev/null || { printf '%s\n' 'rustup is not installed; install it from https://rustup.rs' >&2; exit 2; }
    case "$(command -v cargo)" in "${CARGO_HOME:-$HOME/.cargo}"/bin/cargo) ;; *) printf '%s\n' "cargo resolves to $(command -v cargo), not rustup's proxy; put ~/.cargo/bin first on PATH" >&2; exit 2;; esac
    pin=$(sed -n 's/^channel = "\(.*\)"$/\1/p' rust-toolchain.toml); active=$(rustup show active-toolchain); case "$active" in "$pin"-*" (overridden by '"*"/rust-toolchain.toml')") printf '%s\n' "$active" ;; *) printf '%s\n' "the active toolchain is $active; it must be $pin, selected by rust-toolchain.toml; unset RUSTUP_TOOLCHAIN or run rustup override unset; if the pin is missing, run just install-toolchain" >&2; exit 2;; esac

# Installs the toolchain and components rust-toolchain.toml names.
[group('setup')]
[group('network')]
[doc('Install the Rust toolchain and components pinned in rust-toolchain.toml')]
install-toolchain:
    rustup toolchain install

# Tools conda-forge lacks into .tools/bin (network). cargo-binstall comes from
# the pixi environment. tools.txt is binary-only: a release archive or nothing.
# tools-source.txt holds tools with no release binary, so its loop may compile,
# and cargo-binstall passes --locked through to `cargo install`. It tries a
# signed cargo-quickinstall build first, and would take one that appeared for
# the pin; --only-signed refuses an unsigned one, and an upstream release
# asset, which nothing would sign, is refused too. That pass runs without a
# GitHub token, so no build script it compiles can read one; its one quickinstall lookup needs no rate-limit lift.
# A pass whose list is empty is skipped, since cargo binstall with no crate
# fails; the guard is plain sh, so it holds for GNU and BSD alike. sed, not
# grep, strips the comments: it exits 0 on a list with no pins but still fails,
# and so fails the recipe, when the file is missing or unreadable. The last list,
# tools-sha256.txt, names files with their sha256, and cargo-binstall has no part in it.
[group('setup')]
[group('network')]
[doc('Install non-conda tools from the three tools lists into .tools/bin')]
install-tools: _env
    pins=$(sed -e '/^#/d' -e '/^$/d' tools.txt); [ -z "$pins" ] || cargo binstall --root .tools --no-confirm --locked --disable-strategies compile $pins
    pins=$(sed -e '/^#/d' -e '/^$/d' tools-source.txt); [ -z "$pins" ] || env -u GITHUB_TOKEN -u GH_TOKEN cargo binstall --root .tools --no-confirm --locked --disable-strategies crate-meta-data --only-signed --no-discover-github-token $pins
    sh scripts/install_pinned.sh tools-sha256.txt .tools/bin

# Cargo.lock, pixi.lock and gleam/manifest.toml, exactly as committed. Never
# rewrites any of them. The fetched Hex packages go first, because Gleam takes
# what stands in their folder at its word. It brings them back from its own cache.
[group('setup')]
[group('network')]
[doc('Install what the three lockfiles name, as committed; run after pulling')]
sync:
    cargo fetch --locked
    pixi install --frozen
    just _gleam-env
    python -B scripts/check_gleam_manifest.py gleam --before-fetch
    rm -rf gleam/build/packages
    just _in-gleam gleam deps download

[group('setup')]
[group('network')]
[doc('Relock Cargo.lock and pixi.lock after manifest edits (writes tracked files)')]
lock:
    cargo update --workspace
    pixi lock

# Within the manifest's constraints only; every tool pin is exact while Python
# is a minor-version range ("3.14.*"), so this moves transitives (openssl,
# libcxx, the Python patch level). `pixi upgrade` rewrites the pins themselves
# and is not this recipe.
[group('setup')]
[group('network')]
[doc('Update dependencies to newest allowed versions (writes tracked files)')]
lock-upgrade:
    cargo update
    pixi update

# Offline, like every gate recipe: a cold Cargo cache fails rather than
# fetching the registry index (`just sync` fills it), and an offline solve on a
# stale lock still fails, which is the right answer. --dry-run because pixi
# would otherwise rewrite a stale lock from that restricted solve.
[group('gate')]
[doc('Verify Cargo.lock and pixi.lock match manifests offline')]
lock-check:
    cargo update --workspace --locked --offline || { printf '%s\n' 'stale lock: run just lock; cold cache: run just sync' >&2; exit 1; }
    pixi lock --check --offline --dry-run || { printf '%s\n' 'stale lock: run just lock; cold cache: run just sync' >&2; exit 1; }

# The shim, then every hook environment (seven clones; Go under prek's cache;
# the ripsecrets build with the machine's rustup and the pinned toolchain, which
# fails if PREK_HOME is inside this checkout, a Cargo workspace), so
# that `just check` never fetches. lychee is `language: script` and downloads
# its binary at first run, not at prepare, so it is run once here on one
# Markdown file; its exit status is lint's business, not this recipe's. Its
# checkout pins `stable`, and its script's cargo-binstall calls rustc, so
# without RUSTUP_AUTO_INSTALL=0 rustup would install that toolchain.
[group('setup')]
[group('network')]
[doc('Install pre-commit hooks and environments; primary checkout only')]
install-hooks: _env
    git rev-parse --is-inside-work-tree >/dev/null
    [ "$(git rev-parse --git-common-dir)" = "$(git rev-parse --git-dir)" ] || { printf '%s\n' 'install-hooks cannot run in a secondary worktree; run just install-hooks in the primary checkout instead' >&2; exit 2; }
    prek install --overwrite --hook-type=pre-commit --prepare-hooks
    prek prepare-hooks --config .pre-commit-fix.yaml
    -RUSTUP_AUTO_INSTALL=0 prek run lychee --files README.md

# ---------------------------------------------------------------- develop ---

# Timings measure the machine: run manually, never in CI or the gate.
[group('report')]
[doc('Run workspace benchmarks manually (none today)')]
bench *args:
    cargo bench --workspace --all-features --locked --bench '*' "$@"

[group('develop')]
[doc('Compile the workspace with all features')]
build:
    cargo build --workspace --all-features --locked

# Needs docker; builds the linux/amd64 image and sits outside just check.
[group('develop')]
[group('network')]
[doc('Build the linux/amd64 container image with Docker')]
image:
    docker build --platform linux/amd64 --tag pachinko:dev .

# nextest runs the unit and integration tests; it cannot run doctests, so those
# follow through cargo test when no arguments are given. With arguments, filter
# nextest only so one test can be run by name. INSTA_UPDATE=no makes a mismatch
# fail without a pending file, which would trip the gate's worktree check.
[group('develop')]
[doc('Run unit, integration, and doc tests (args filter nextest only)')]
test *args: _env
    #!/bin/sh
    set -eu
    export LD_LIBRARY_PATH="{{pixi_lib}}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    export DYLD_FALLBACK_LIBRARY_PATH="{{pixi_lib}}${DYLD_FALLBACK_LIBRARY_PATH:+:$DYLD_FALLBACK_LIBRARY_PATH}"
    export PYTHONHOME="{{justfile_directory()}}/.pixi/envs/default"
    if [ "$#" -eq 0 ]; then
        INSTA_UPDATE=no cargo nextest run --workspace --all-features --locked
        cargo test --doc --workspace --all-features --locked
    else
        INSTA_UPDATE=no cargo nextest run --workspace --all-features --locked "$@"
    fi

[group('gate')]
[doc('Run doc tests with all features')]
test-doc:
    LD_LIBRARY_PATH="{{pixi_lib}}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" DYLD_FALLBACK_LIBRARY_PATH="{{pixi_lib}}${DYLD_FALLBACK_LIBRARY_PATH:+:$DYLD_FALLBACK_LIBRARY_PATH}" PYTHONHOME="{{justfile_directory()}}/.pixi/envs/default" cargo test --doc --workspace --all-features --locked

# Every doctest with default features. No library here has default features, so
# this is the build a user of the crate gets, and a doc example that needs
# `testing` must guard its lines with `# #[cfg(feature = "testing")]`.
# Each package runs on its own, so a sibling's dev-dependency features cannot
# unify into its doctest build. A package's own dependencies, dev-dependencies
# included, could still enable `testing` in libpachinko, record-queue or pocket.
# So the recipe first reads the feature graph of each package that uses one of
# them, and fails if it names that library's `testing`, or not the library.
[group('gate')]
[doc('Run doc tests with default features (without testing)')]
test-doc-default:
    #!/bin/sh
    set -eu
    # The first argument is a library, and the others are packages that use it.
    testing_is_off() {
        library=$1
        shift
        for package; do
            tree=$(cargo tree --edges features --package "$package" --invert "$library" --locked --offline)
            case $tree in
                *"$library v"*) ;;
                *) printf '%s\n' "$package: cargo tree does not list $library" >&2; exit 1 ;;
            esac
            case $tree in
                *"$library feature \"testing\""*) printf '%s\n' "$package: its default build enables $library's testing feature" >&2; exit 1 ;;
            esac
        done
    }
    testing_is_off libpachinko libpachinko pachinko libpachinko-py
    testing_is_off record-queue record-queue record-queue-py pocket libpachinko-py
    testing_is_off pocket pocket libpachinko-py
    for package in libpachinko pachinko record-queue pocket; do
        cargo test --doc --package "$package" --locked
    done

# Optional baseline overrides discovery. Before any library release, compare this
# branch with main's merge base; afterwards use the latest reachable library tag.
# Outside the full gate: API compatibility is advisory until the 1.0 release.
# semver-checks does not accept --locked, so prove all locks first and run offline.
[group('report')]
[doc('Report breaking changes to libpachinko API (advisory)')]
semver baseline="": lock-check
    #!/bin/sh
    set -eu
    baseline="$1"
    if [ -z "$baseline" ]; then
        tags=$(git tag --merged HEAD --list 'libpachinko-v[0-9]*')
        if [ -n "$tags" ]; then
            baseline=$(git describe --tags --match 'libpachinko-v[0-9]*' --abbrev=0 HEAD)
        else
            main_ref=main
            if git show-ref --verify --quiet refs/remotes/origin/main; then
                main_ref=origin/main
            fi
            baseline=$(git merge-base HEAD "$main_ref")
        fi
    fi
    git rev-parse --verify "$baseline^{commit}" >/dev/null
    printf 'semver: libpachinko baseline %s\n' "$baseline"
    CARGO_NET_OFFLINE=true cargo semver-checks -p libpachinko --baseline-rev "$baseline"

# Snapshots match, and every .snap file is referenced by a test.
# Run the whole suite so the orphan check sees every reference. --check and
# INSTA_UPDATE=no fail mismatches without writing pending files.
# cargo-insta 1.49.0 forwards trailing options as test arguments, so nextest
# rejects --locked. Check the locks first, offline, before cargo-insta runs.
# Doctests already have their own gate; disabling its extra run avoids a warning.
[group('gate')]
[doc('Verify snapshots match and every .snap file is referenced')]
snapshots-check: lock-check
    LD_LIBRARY_PATH="{{pixi_lib}}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" DYLD_FALLBACK_LIBRARY_PATH="{{pixi_lib}}${DYLD_FALLBACK_LIBRARY_PATH:+:$DYLD_FALLBACK_LIBRARY_PATH}" PYTHONHOME="{{justfile_directory()}}/.pixi/envs/default" INSTA_UPDATE=no CARGO_NET_OFFLINE=true cargo insta test --check --unreferenced reject --test-runner nextest --disable-nextest-doctest --workspace --all-features

# Interactive review for a person at a terminal.
[group('develop')]
[doc('Review pending snapshots at a terminal (writes tracked files)')]
snapshots-review:
    cargo insta review --workspace

# The snapshot recipe that writes: rerun and accept without a terminal.
# Read the diff before committing, and explain each intended change. A .snap
# file no test refers to, left by a renamed or removed test, is deleted, so the
# deletion shows in the diff instead of blocking the accept.
[group('develop')]
[doc('Accept pending snapshots, delete unused .snap files (writes tracked files)')]
snapshots-accept: lock-check
    LD_LIBRARY_PATH="{{pixi_lib}}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" DYLD_FALLBACK_LIBRARY_PATH="{{pixi_lib}}${DYLD_FALLBACK_LIBRARY_PATH:+:$DYLD_FALLBACK_LIBRARY_PATH}" PYTHONHOME="{{justfile_directory()}}/.pixi/envs/default" INSTA_UPDATE=new CARGO_NET_OFFLINE=true cargo insta test --accept --unreferenced delete --test-runner nextest --disable-nextest-doctest --workspace --all-features

# ----------------------------------------------------------------- format ---

[group('develop')]
[doc('Format Rust, TOML, and Python files (writes tracked files)')]
format: _env
    cargo fmt --all
    taplo fmt
    for package in {{py_packages}}; do ruff format --cache-dir target/ruff-cache --config "crates/$package/pyproject.toml" "crates/$package/python" "crates/$package/tests"; done

# Automatic repairs. The fix config is run twice because a
# fixer's first pass may itself fail on what another fixer then repairs.
[group('develop')]
[doc('Apply automatic repairs then run lint (writes tracked files)')]
fix: _env
    -prek run --all-files --config .pre-commit-fix.yaml
    prek run --all-files --config .pre-commit-fix.yaml
    just _fix-untracked
    cargo clippy --workspace --all-targets --all-features --locked --fix --allow-dirty --allow-staged
    just lint

# The same two fixer passes over untracked files Git does not ignore, which
# `--all-files` leaves out, as `lint` reads them, over one list; the first pass
# may fail on what a fixer repaired, the second must pass. The leading
# underscore keeps it out of `just --list`.
_fix-untracked:
    just _prek-untracked .pre-commit-fix.yaml 2

# prek over every untracked file Git does not ignore, with the given hook
# configuration; skipped when there is none. The list goes through a file
# outside the worktree, not a pipe, so a failing `git ls-files` fails the
# recipe; -z and xargs -0 keep a path with a space or a newline whole. prek
# hands paths to hooks without `--`, so a path that begins with `-`, such as
# `--help`, would be read as an option: it is named and fails the recipe
# instead, and the other paths are still checked. Nothing is staged:
# `git add -N` would change the index `just check` snapshots. With `passes` 2
# the same list is run twice, and only the first run's failure is ignored.
_prek-untracked config passes="1":
    #!/bin/sh
    set -eu
    config=$1
    passes=$2
    case $passes in
        1 | 2) ;;
        *) printf "%s\n" "passes must be 1 or 2, not $passes" >&2; exit 2 ;;
    esac
    list=$(mktemp)
    trap 'rm -f "$list"' EXIT
    git ls-files -z --others --exclude-standard >"$list"
    if [ ! -s "$list" ]; then
        exit 0
    fi
    # The inner shell takes the configuration as $0 and the paths as $@.
    run() {
        xargs -0 sh -c '
            bad=0
            n=$#
            for f do
                case $f in
                    -*) printf "%s\n" "untracked path begins with -: $f" >&2; bad=1 ;;
                    *) set -- "$@" "$f" ;;
                esac
            done
            shift "$n"
            if [ "$#" -gt 0 ]; then
                prek run --config "$0" --files "$@" || bad=1
            fi
            exit "$bad"
        ' "$config" <"$list"
    }
    if [ "$passes" = 2 ]; then
        run || true
    fi
    run

# ------------------------------------------------------------------ check ---

# prek's `--all-files` reads tracked files only, so `_prek-untracked` runs the
# hook gate a second time over every untracked file Git does not ignore.
[group('gate')]
[doc('Run pre-commit hooks on tracked and unignored untracked files')]
lint: _env
    prek run --all-files
    just _prek-untracked .pre-commit-config.yaml

[group('gate')]
[doc('Check Rust formatting with rustfmt')]
fmt-check:
    cargo fmt --all --check

[group('gate')]
[doc('Check TOML formatting and lint with taplo')]
toml-check: _env
    taplo fmt --check
    taplo lint

# Every lint the manifests declare, as errors. The manifests say `warn` so a
# local build never breaks mid-edit; this is where warnings become failures.
[group('gate')]
[doc('Run clippy on all targets and features with warnings as errors')]
clippy:
    cargo clippy --workspace --all-targets --all-features --locked -- -D warnings

# Gate 7: complexity, cohesion and coupling, through rustqual against
# rustqual.toml, once per crate. The version check comes first: rustqual's
# version decides what the gate reports, so a missing .tools/bin/rustqual must
# not fall through to another one on PATH. The effect bans and their probe are
# gate 8 (`effects`).
[group('gate')]
[doc('Check complexity, cohesion, and coupling with rustqual')]
metrics:
    #!/bin/sh
    set -eu
    pin=$(sed -n 's/^rustqual@//p' tools-source.txt)
    have=$(rustqual --version 2>/dev/null | sed -n 's/^rustqual //p')
    if [ "$have" != "$pin" ]; then
        printf 'metrics: rustqual %s on PATH, tools-source.txt pins %s; run just install-tools\n' "${have:-missing}" "$pin" >&2
        exit 1
    fi
    rustqual crates/libpachinko --config rustqual.toml --fail-on-warnings --format github
    rustqual crates/pachinko --config rustqual.toml --fail-on-warnings --format github
    rustqual crates/record-queue --config rustqual.toml --fail-on-warnings --format github
    rustqual crates/pocket --config rustqual.toml --fail-on-warnings --format github
    rustqual crates/record-queue-py --config rustqual.toml --fail-on-warnings --format github
    rustqual crates/libpachinko-py --config rustqual.toml --fail-on-warnings --format github

# Gate 8: pure library crates (libpachinko, record-queue and pocket) perform no
# effect themselves (decisions 0008, 0041 and 0043). The script checks their
# dependency trees and sources against the bans, then runs the same checks over
# tests/fixtures/effects-violation, which breaks each ban once, and fails unless
# every ban fires there and none fires on the pachinko crate.
[group('gate')]
[doc('Verify pure libraries use no banned effects and every ban fires')]
effects:
    sh scripts/check-effects.sh

# Every feature combination compiles. Not --no-dev-deps: that rewrites Cargo.toml
# while it runs and would trip the worktree snapshot on a crash.
[group('gate')]
[doc('Check that every feature combination compiles')]
features:
    #!/bin/sh
    set -eu
    pin=$(sed -n 's/^cargo-hack@//p' tools.txt)
    have=$(cargo hack --version 2>/dev/null | sed -n 's/^cargo-hack //p')
    if [ "$have" != "$pin" ]; then
        printf 'features: cargo-hack %s on PATH, tools.txt pins %s; run just install-tools\n' "${have:-missing}" "$pin" >&2
        exit 1
    fi
    cargo hack check --workspace --feature-powerset --locked

# Runs every nextest test under instrumentation and enforces the floor. Doctests
# are not measured (nightly-only in llvm-cov); test-doc runs them uncovered.
# llvm-cov does not create the lcov file's directory, so the recipe does.
# INSTA_UPDATE=no fails a mismatch without a pending file that would trip the
# gate's worktree check.
[group('gate')]
[doc('Run instrumented tests and enforce the 90% line coverage floor')]
coverage: _env
    LD_LIBRARY_PATH="{{pixi_lib}}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" DYLD_FALLBACK_LIBRARY_PATH="{{pixi_lib}}${DYLD_FALLBACK_LIBRARY_PATH:+:$DYLD_FALLBACK_LIBRARY_PATH}" PYTHONHOME="{{justfile_directory()}}/.pixi/envs/default" INSTA_UPDATE=no cargo llvm-cov nextest --workspace --all-features --locked --no-report
    cargo llvm-cov report --fail-under-lines {{coverage_floor}} --show-missing-lines
    mkdir -p target/llvm-cov
    cargo llvm-cov report --lcov --output-path target/llvm-cov/lcov.info

[group('gate')]
[doc('Build workspace API documentation with warnings as errors')]
doc:
    RUSTDOCFLAGS="-D warnings --cfg docsrs" cargo doc --workspace --no-deps --all-features --locked

# Verify public API traits (Send, Sync, Clone, no lifetime), Error-is-enum, and
# asserting doc examples via rustdoc JSON, probed against its fixture crate.
[group('gate')]
[doc('Verify public API traits, error enums, and asserting doc examples')]
public-api: _env
    python -B scripts/check_public_api.py

# What GitHub Pages serves: the API reference `doc` builds, from an empty
# target/doc so that nothing stale is published, and a root index.html that
# links to both crates' pages, because stable rustdoc writes none. Not a
# gate and outside `just check`: `doc` is the gate, and this adds one file
# to what it built. The flags are `doc`'s own, through the recipe, so the
# hosted reference is the one the gate proved.
[group('develop')]
[doc('Build the API reference into target/doc as GitHub Pages serves it')]
site:
    rm -rf target/doc
    just doc
    printf '%s\n' '<!doctype html>' '<html lang="en">' '<meta charset="utf-8">' '<title>pachinko: API reference</title>' '<p><a href="libpachinko/index.html">The libpachinko API reference</a></p>' '<p><a href="pachinko/index.html">The pachinko API reference</a></p>' '<p><a href="record_queue/index.html">The record-queue API reference</a></p>' '<p><a href="pocket/index.html">The pocket API reference</a></p>' '</html>' > target/doc/index.html

# Licences, bans and sources are answerable offline once `just sync` has run.
[group('gate')]
[doc('Check dependency licences, bans, and sources offline')]
deny: _env
    cargo deny --locked check licenses bans sources

# Advisories need the RustSec database over the network, so this sits outside
# `just check` for the same reason check-links-online does.
[group('report')]
[group('network')]
[doc('Check dependencies for RustSec security advisories')]
audit: _env
    cargo deny --locked check advisories

# Mutation testing, a report and never a gate: it grows with the workspace towards
# hours, and a mutant that survives asks for a judgement. It mutates a copy of the
# tree, so the worktree gains only mutants.out/, which Git ignores; the copy leaves
# out what Git ignores, or it would carry .pixi/ and .tools/ into every build.
# `cargo test`, not nextest, because nextest skips doctests and a mutant only a
# doc example catches would be reported missed. Exit 2 means a mutant survived.
[group('report')]
[doc('Run mutation tests into mutants.out/ (slow; exits 2 if any survive)')]
mutants *args: _env
    LD_LIBRARY_PATH="{{pixi_lib}}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" DYLD_FALLBACK_LIBRARY_PATH="{{pixi_lib}}${DYLD_FALLBACK_LIBRARY_PATH:+:$DYLD_FALLBACK_LIBRARY_PATH}" PYTHONHOME="{{justfile_directory()}}/.pixi/envs/default" cargo mutants --workspace --all-features --gitignore=true --cargo-arg=--locked "$@"

[group('gate')]
[doc('Check for unused crate dependencies with cargo-shear')]
deps-unused: _env
    cargo shear --locked --offline

# --------------------------------------------------------------- documents ---

[group('gate')]
[doc('Check Markdown, spelling, local links, doc contract, and SVGs')]
check-docs: _env
    prek run --all-files markdownlint-cli2 typos lychee
    bg-validate-docs
    python scripts/diagrams.py --check

[group('gate')]
[doc('Test repo check scripts and run the agent, skill, and Justfile check')]
check-agents: _env
    python -B -m unittest discover -s tests/scripts
    python -B scripts/check_agents.py

# The specifications, checked mechanically: `alliumpy gate` runs upstream check
# and analyse together, failing on any diagnostic (info included), finding, or
# unreadable file, and emits GitHub annotations in CI. `scripts/check_specs.py`
# rejects stale or malformed waivers and undefined config references, and checks
# the names in the board's specification and in the layer map. Each run takes
# every folder that its modules import from, because a `use` of a module
# outside the run fails as unresolved. docs/specs/ runs alone, which shows that
# the board's specification needs no other. Waiver terms:
# docs/how-to/work-with-the-specs.md.
[group('gate')]
[doc('Verify Allium specs: diagnostics, findings, waivers, config refs, and the layer map')]
check-specs: _env
    #!/bin/sh
    set -eu
    fmt=text
    if [ "${GITHUB_ACTIONS:-}" = "true" ]; then
        fmt=github
    fi
    alliumpy gate --fail-on info --fail-on-findings --format "$fmt" \
        docs/specs/
    alliumpy gate --fail-on info --fail-on-findings --format "$fmt" \
        crates/record-queue/specs/ crates/record-queue-py/specs/
    alliumpy gate --fail-on info --fail-on-findings --format "$fmt" \
        crates/record-queue/specs/ crates/pocket/specs/ crates/libpachinko-py/specs/
    python -B scripts/check_specs.py

# Resolves a specification module name under docs/specs/, crates/pocket/specs/,
# crates/record-queue/specs/, crates/record-queue-py/specs/ or
# crates/libpachinko-py/specs/, or accepts an explicit .allium path.
[private]
_resolve-spec module:
    #!/bin/sh
    set -eu
    if [ -f "$1" ]; then
        printf '%s\n' "$1"
    elif [ -f "docs/specs/$1.allium" ]; then
        printf '%s\n' "docs/specs/$1.allium"
    elif [ -f "crates/pocket/specs/$1.allium" ]; then
        printf '%s\n' "crates/pocket/specs/$1.allium"
    elif [ -f "crates/record-queue/specs/$1.allium" ]; then
        printf '%s\n' "crates/record-queue/specs/$1.allium"
    elif [ -f "crates/record-queue-py/specs/$1.allium" ]; then
        printf '%s\n' "crates/record-queue-py/specs/$1.allium"
    elif [ -f "crates/libpachinko-py/specs/$1.allium" ]; then
        printf '%s\n' "crates/libpachinko-py/specs/$1.allium"
    else
        printf 'spec not found: %s (checked docs/specs/, crates/pocket/specs/, crates/record-queue/specs/, crates/record-queue-py/specs/ and crates/libpachinko-py/specs/)\n' "$1" >&2
        exit 1
    fi

# The test obligations allium derives from one module, as JSON: what each
# rule, invariant, transition and surface clause would have a test for. A
# suggestion list for a test list, not a gate: nothing asserts on it and it
# is outside `just check`. `allium plan` takes one file and plans that module
# alone, reading no import. The binary is named by path so that a missing
# .pixi/envs/default/bin/allium fails here and does not fall through to another
# allium on PATH.
[group('report')]
[doc('Print test obligations for one specification module as JSON')]
plan-spec module: _env
    #!/bin/sh
    set -eu
    spec=$(just _resolve-spec "$1")
    .pixi/envs/default/bin/allium plan "$spec"

# The parsed domain model (entities, config, rules, and surfaces) for one
# specification module, as JSON. A report, not a gate, and outside `just check`.
# The binary is named by path for the same reason as `plan-spec`.
[group('report')]
[doc('Print the domain model for one specification module as JSON')]
model-spec module: _env
    #!/bin/sh
    set -eu
    spec=$(just _resolve-spec "$1")
    .pixi/envs/default/bin/allium model "$spec"

# Redraw the SVG diagrams embedded in the handbook from scripts/diagrams.py,
# which owns their layout and words: edit the script, never an SVG. It writes
# under docs/, so it is outside `just check`; `just check-docs` and the
# `diagrams` pre-commit hook check every SVG under docs/ against the script
# with `--check`.
[group('develop')]
[doc('Redraw handbook SVGs from scripts/diagrams.py (writes tracked files)')]
diagrams: _env
    python scripts/diagrams.py

[group('report')]
[group('network')]
[doc('Check external Markdown links with lychee')]
check-links-online: _env
    prek run --all-files --hook-stage manual lychee-online

# ------------------------------------------------------------------ python ---

# Builds the PyO3 wheels offline into target/wheels/ and unpacks them into
# target/py-site/ so nothing is written inside crates/ or .pixi/ and
# `just check-clean` stays green.
[group('develop')]
[doc('Build the Python wheels offline and unpack into target/py-site')]
py-build: _env
    #!/bin/sh
    set -eu
    rm -rf target/wheels target/py-site
    mkdir -p target/wheels target/py-site
    for package in {{py_packages}}; do
        maturin build --manifest-path "crates/$package/Cargo.toml" --interpreter "$PYO3_PYTHON" --out target/wheels --locked --offline
    done
    python -B -c 'import glob, zipfile; wheels = glob.glob("target/wheels/*.whl"); assert len(wheels) == 2, wheels; [zipfile.ZipFile(wheel).extractall("target/py-site") for wheel in wheels]'

[group('develop')]
[doc('Build bindings and open an interactive Python shell')]
py-shell: py-build
    PYTHONPATH="{{justfile_directory()}}/target/py-site${PYTHONPATH:+:$PYTHONPATH}" python -B

[group('gate')]
[doc('Check Python lint and formatting with ruff')]
py-lint: _env
    #!/bin/sh
    set -eu
    for package in {{py_packages}}; do
        ruff check --cache-dir target/ruff-cache --config "crates/$package/pyproject.toml" "crates/$package/python" "crates/$package/tests"
        ruff format --check --cache-dir target/ruff-cache --config "crates/$package/pyproject.toml" "crates/$package/python" "crates/$package/tests"
    done

[group('gate')]
[doc('Type-check Python bindings and stubs with ty')]
py-typecheck: _env
    #!/bin/sh
    set -eu
    for package in {{py_packages}}; do
        ty check --python "$PYO3_PYTHON" --extra-search-path "crates/$package/python" "crates/$package/python" "crates/$package/tests"
    done

# Runs pytest once for each package, because both have a tests/test_smoke.py. A
# path runs only the package that owns it. pytest exits 5 when it selects no test:
# with a filter (-k, -m or --deselect), that fails only if neither package has a
# match.
[group('gate')]
[doc('Build Python bindings offline and run the pytest suites (args go to pytest)')]
py-test *args: lock-check py-build
    #!/bin/sh
    set -eu
    export HYPOTHESIS_STORAGE_DIRECTORY="{{justfile_directory()}}/target/hypothesis"
    export PYTHONPATH="{{justfile_directory()}}/target/py-site${PYTHONPATH:+:$PYTHONPATH}"
    run_pytest() {
        package=$1
        shift
        python -B -m pytest -o cache_dir="{{justfile_directory()}}/target/pytest-cache/$package" -c "crates/$package/pyproject.toml" "$@"
    }
    owner=""
    filtered=""
    value_next=""
    for arg; do
        if [ -n "$value_next" ]; then
            value_next=""
            continue
        fi
        case ${arg#./} in
            -k | -m | --deselect) filtered=1; value_next=1; continue ;;
            -k* | -m* | --deselect=*) filtered=1; continue ;;
            -*) continue ;;
            crates/record-queue-py | crates/record-queue-py/*) package=record-queue-py ;;
            crates/libpachinko-py | crates/libpachinko-py/*) package=libpachinko-py ;;
            */*) printf 'py-test: %s: write a path as crates/record-queue-py/... or crates/libpachinko-py/...\n' "$arg" >&2; exit 2 ;;
            *) continue ;;
        esac
        if [ "${owner:-$package}" != "$package" ]; then
            printf '%s\n' 'py-test: give the paths of one package at a time' >&2
            exit 2
        fi
        owner=$package
    done
    if [ -n "$owner" ]; then
        run_pytest "$owner" "$@"
        exit
    fi
    status=5
    for package in {{py_packages}}; do
        rc=0
        run_pytest "$package" "crates/$package/tests" "$@" || rc=$?
        case $rc in
            0) status=0 ;;
            5) [ -n "$filtered" ] || exit 5 ;;
            *) exit "$rc" ;;
        esac
    done
    exit "$status"

# ------------------------------------------------------------------- gleam ---

# An environment from before a pull can hold another Gleam or Erlang than
# pyproject.toml pins, and a copy elsewhere on PATH cannot pass for it. Erlang
# itself reports only its major release; the patch level is in OTP_VERSION. Gleam
# calls rebar3 by name for the packages in Erlang.
[private]
_gleam-env: _env
    #!/bin/sh
    set -eu
    env="{{justfile_directory()}}/.pixi/envs/default"
    for tool in gleam erl erlc escript; do
        if [ "$(command -v "$tool")" != "$env/bin/$tool" ]; then
            printf '%s is not in the pixi environment; run just sync\n' "$tool" >&2
            exit 1
        fi
    done
    require() {
        pin=$(sed -n "s/^$1 = \"==\\(.*\\)\"\$/\\1/p" pyproject.toml)
        if [ -z "$pin" ] || [ "$2" != "$pin" ]; then
            printf '%s %s is installed, pyproject.toml pins %s; run just sync\n' "$1" "${2:-missing}" "${pin:-nothing}" >&2
            exit 1
        fi
    }
    require gleam "$(gleam --version | sed -n 's/^gleam //p')"
    require erlang "$(cat "$env"/lib/erlang/releases/*/OTP_VERSION 2>/dev/null || :)"
    if ! grep -q '^rebar3 ' tools-sha256.txt || [ "$(command -v rebar3)" != "{{justfile_directory()}}/.tools/bin/rebar3" ]; then
        printf '%s\n' 'rebar3 is not the one that tools-sha256.txt pins; run just install-tools' >&2
        exit 1
    fi
    sh scripts/install_pinned.sh --check tools-sha256.txt .tools/bin

# Runs a command in gleam/ and fails if it rewrote manifest.toml, which Gleam
# does without a word where the check before it missed a difference.
[private]
_in-gleam +command:
    #!/bin/sh
    set -eu
    cd gleam
    before=$(cksum < manifest.toml)
    status=0
    "$@" || status=$?
    if [ "$(cksum < manifest.toml)" != "$before" ]; then
        printf '%s\n' 'the command rewrote gleam/manifest.toml; read the diff' >&2
        exit 1
    fi
    exit "$status"

[group('develop')]
[doc('Format the Gleam code (writes tracked files)')]
gleam-format: _gleam-env
    gleam format gleam/src gleam/test

[group('gate')]
[doc('Check the formatting of the Gleam code')]
gleam-fmt-check: _gleam-env
    gleam format --check gleam/src gleam/test

# Gleam has no locked mode: it rewrites a stale manifest.toml and fetches a
# missing package, and exits 0. Each recipe that needs packages depends on this,
# so that none of them does either.
[group('gate')]
[doc('Verify that gleam.toml, manifest.toml and the fetched packages agree')]
gleam-manifest-check: _gleam-env
    python -B scripts/check_gleam_manifest.py gleam

# The package's own output goes first: Gleam 1.19.1 repeats most warnings of a
# module that is already compiled, but not that of a detached doc comment.
[group('gate')]
[doc('Build the Gleam code offline with warnings as errors')]
gleam-build: gleam-manifest-check
    rm -rf gleam/build/dev/erlang/pachinko
    just _in-gleam gleam build --warnings-as-errors

[group('gate')]
[doc('Lint the Gleam code with glinter, warnings as errors')]
gleam-lint: gleam-manifest-check
    just _in-gleam sh ../scripts/run_glinter.sh

# The program that `gleam-serve` runs, into gleam/build/erlang-shipment. Gleam
# compiles all of it anew each time, and then names a start script of its own, which
# is not the one to use.
[private]
_gleam-export: gleam-manifest-check
    just _in-gleam gleam export erlang-shipment

# Flags go to `pachinko serve`. What the build says shows only if it fails, so the
# output is that of the service.
[group('develop')]
[no-exit-message]
[doc('Build and run the Gleam service in the foreground, with the given flags')]
gleam-serve *args:
    #!/bin/sh
    set -eu
    output=$(just _gleam-export 2>&1) || { printf '%s\n' "$output" >&2; exit 1; }
    exec scripts/run_gleam_serve.sh serve "$@"

# Some tests start the program.
[group('gate')]
[doc('Run the Gleam tests')]
gleam-test: _gleam-export
    just _in-gleam gleam test

# Drives the started service over HTTP (Oracle rulings O44 and O45). `gleam-build` also
# compiles the test launcher. Arguments name test groups.
[group('gate')]
[doc('Run the black-box tests against the started Gleam service')]
gleam-blackbox *groups: gleam-build _gleam-export
    python -B gleam/blackbox/run.py "$@"

[group('gate')]
[doc('Verify that gleam/SPEC_COVERAGE.md cites a test for each name of the spec')]
gleam-spec-coverage: _env
    python -B scripts/check_gleam_spec_coverage.py

# A report with no floor, so outside the gate (Oracle ruling O10, decision 0044).
[group('report')]
[doc('Report the lines that the Gleam tests run, into gleam/build/coverage')]
gleam-coverage: gleam-build _gleam-export
    python -B scripts/gleam_coverage.py

# The figures depend on the machine, so they are no gate (decision 0017).
[group('report')]
[doc('Measure the publishes and the acks per second of the Gleam service')]
gleam-load: _gleam-export
    python -B scripts/gleam_load.py

# --------------------------------------------------------------- aggregate ---

[group('gate')]
[doc('Verify worktree is clean, or unchanged since check started')]
check-clean baseline="": _env
    bg-project-check clean "$1"

# The complete gate: the recipes pyproject.toml lists, in order, with the
# worktree snapshotted between each, then check-clean.
[group('gate')]
[doc('Run every read-only quality gate in order with worktree snapshots')]
check: _env
    bg-project-check run
