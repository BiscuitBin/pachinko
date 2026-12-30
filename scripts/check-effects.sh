#!/bin/sh
# Gate 8: libpachinko performs no effect itself (decision 0008). Two mechanisms,
# each checked three ways:
#
# - Crates: libpachinko's normal dependency tree, from `cargo tree`, names no
#   banned crate. It covers transitives and every target, and leaves development
#   dependencies exempt, so a test may use a seeded generator.
# - std APIs: clippy's disallowed-methods and disallowed-types, from the entries
#   in crates/libpachinko/clippy.toml whose reason begins `effect:`. Clippy
#   resolves names, so an alias, a glob, a macro body or a method on a value
#   passed in is caught as surely as a full path. Clippy reads that file for
#   libpachinko alone, so pachinko keeps every effect.
#
# The checks, in order: (0) the libpachinko clippy.toml still restates the root
# one, which it shadows; (1) libpachinko trips no ban; (2) the fixture under
# tests/fixtures/effects-violation trips every ban exactly once, read by the same
# matchers checks 1 and 3 decide with, so a ban that cannot fire, or a matcher that
# cannot see it, fails the gate; (3) pachinko trips no std-API ban. Offline throughout: the fixture's crates are path stubs.
#
# The fixture is also the inventory: its stubs under deps/ and the `// ban:` tags
# on its breaks must name exactly the bans above and in clippy.toml, so deleting
# a ban from one list without the other fails the gate.
set -eu

# The crate bans: one name per line, then why. Only the first field is read.
banned_crates='
rand       randomness, reached through a trait libpachinko defines
rand_core  randomness, the same
getrandom  randomness from the operating system
tokio      an async runtime: threads, the clock and the network
async-std  an async runtime, the same
smol       an async runtime, the same
mio        an operating-system event loop over the network
socket2    the network
'
# The std-API bans live in clippy's file, which is where clippy reads them.
api_bans=crates/libpachinko/clippy.toml
fixture=tests/fixtures/effects-violation
# Its own target directory, so this gate's clippy runs never invalidate gate 6's.
target=target/effects

# A CLIPPY_CONF_DIR in the caller's environment would replace the file clippy
# finds for each crate; every run below sets it, or leaves it unset, on purpose.
unset CLIPPY_CONF_DIR
# Every match below reads cargo's plain text. CI sets CARGO_TERM_COLOR=always,
# and colour codes would hide every finding from the matchers, so each cargo
# run passes --color never, which outranks that variable and any cargo config.
# A progress bar forced on shares stderr with the findings and can glue itself to
# one, a warnings setting of allow or deny would hide the fixture's findings or
# fail its build, and a debug-assertions override would turn check 1's release pass
# into another debug one, so each is pinned here; cargo ranks these variables above
# its config files and the manifests' profiles. A lint cap in RUSTFLAGS or a
# config's rustflags is not overridden: the probe then sees nothing fire, and its
# failure names that cause.
export CARGO_TERM_PROGRESS_WHEN=never
export CARGO_BUILD_WARNINGS=warn
export CARGO_PROFILE_DEV_DEBUG_ASSERTIONS=true
export CARGO_PROFILE_TEST_DEBUG_ASSERTIONS=true
export CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=false

crate_names=$(printf '%s\n' "$banned_crates" | awk 'NF { print $1 }' | sort)
api_paths=$(sed -n 's/^ *{ path = "\([^"]*\)", reason = "effect:.*/\1/p' "$api_bans" | sort)
if [ -z "$crate_names" ] || [ -z "$api_paths" ]; then
    printf '%s\n' "effects: no crate bans or no std-API bans were read from this script and $api_bans" >&2
    exit 1
fi
# An effect entry in any other shape would be enforced but never probed.
if [ "$(grep -c 'reason = "effect:' "$api_bans")" -ne "$(printf '%s\n' "$api_paths" | wc -l)" ]; then
    printf '%s\n' "effects: an effect: entry in $api_bans is not one line of the form" \
        '  { path = "...", reason = "effect: ..." },' >&2
    exit 1
fi

# Joins lines with spaces, the form `awk -v` takes portably. No name or path
# here holds a space.
words() {
    printf '%s\n' "$1" | tr '\n' ' '
}

# Prints the lines of the first list that are not in the second.
minus() {
    printf '%s\n' "$1" | awk -v drop="$(words "$2")" '
        BEGIN { n = split(drop, list, " "); for (i = 1; i <= n; i++) skip[list[i]] = 1 }
        NF && !($0 in skip) { print }
    '
}

# Prints the normal dependency tree; the arguments say whose. Every target, so a
# `[target.'cfg(...)'.dependencies]` entry for another platform is seen too.
# Captured by the caller, so a cargo failure aborts under `set -e` instead of
# passing as an empty tree.
crate_tree() {
    cargo tree --color never "$@" -e normal --prefix none --all-features --target all --locked --offline
}

# Prints the banned names in a tree, one per occurrence. Each line reads
# `<name> v<version> [(<source>)]`; the name is matched as a whole field, so
# rand never matches rand_core and the reverse.
banned_in_tree() {
    printf '%s\n' "$1" | awk -v banned="$(words "$crate_names")" '
        BEGIN { n = split(banned, list, " "); for (i = 1; i <= n; i++) ban[list[i]] = 1 }
        $1 in ban { print $1 }
    ' | sort
}

# Prints every path clippy reported as disallowed, one per finding.
disallowed_in_clippy() {
    tick=$(printf '\140')
    printf '%s\n' "$1" | sed -n "s/^[a-z]*: use of a disallowed [a-z]* $tick\([^$tick]*\)$tick\$/\1/p" | sort
}

# Prints the effect paths clippy reported, one per finding. Other lints, the
# root file's HashMap ban included, are gate 6's business.
banned_in_clippy() {
    disallowed_in_clippy "$1" |
        awk -v paths="$(words "$api_paths")" '
            BEGIN { n = split(paths, list, " "); for (i = 1; i <= n; i++) ban[list[i]] = 1 }
            $0 in ban { print }
        ' | sort
}

# Runs clippy with the remaining arguments, which may end in `-- <lint flags>`,
# reading clippy.toml from the directory in $1, or from wherever clippy finds it
# when $1 is empty, and sets `clippy_out` and `clippy_status`. The directory goes
# through `env`, not a `VAR=value` prefix: POSIX leaves a prefix on a function
# call in force after it returns in some shells, and it would then leak into the
# next run. Unless the caller forbids a lint, warnings stay warnings, so the
# status is non-zero only when the code does not compile. Cargo replays a fresh
# crate's cached warnings, so a second run reports what the first did.
run_clippy() {
    conf=$1
    shift
    clippy_status=0
    if [ -n "$conf" ]; then
        clippy_out=$(env CLIPPY_CONF_DIR="$conf" cargo clippy --color never --locked --offline \
            --target-dir "$target" "$@" 2>&1) || clippy_status=$?
    else
        clippy_out=$(cargo clippy --color never --locked --offline --target-dir "$target" "$@" 2>&1) ||
            clippy_status=$?
    fi
}

# Check 0. The effect bans belong to the pure libraries alone, so the root file
# holds none, and every pure library's clippy.toml must restate the root file
# verbatim and carry the same effect: entries as crates/libpachinko/clippy.toml.
if grep -q 'reason = "effect:' clippy.toml; then
    printf '%s\n' 'effects: clippy.toml holds an effect: entry; the bans belong in crates/libpachinko/clippy.toml and crates/record-queue/clippy.toml' >&2
    exit 1
fi
# Then each pure library's file, less comments, blank lines and its effect entries,
# must read line for line as the root file does, in order. Removing the effect
# entries leaves its disallowed-methods array empty, and an empty array, which
# the root file does not have, is dropped too.
normalise() {
    grep -v -e '^ *#' -e '^ *$' -e 'reason = "effect:' "$1" | awk '
        held != "" && $0 == "]" { held = ""; next }
        held != "" { print held; held = "" }
        /^[a-z-]+ = \[$/ { held = $0; next }
        { print }
        END { if (held != "") print held }
    '
}
root_lines=$(normalise clippy.toml)
for crate in libpachinko record-queue; do
    crate_bans="crates/$crate/clippy.toml"
    if [ ! -f "$crate_bans" ]; then
        printf 'effects: missing %s\n' "$crate_bans" >&2
        exit 1
    fi
    crate_lines=$(normalise "$crate_bans")
    if [ "$root_lines" != "$crate_lines" ]; then
        printf '%s\n' "effects: $crate_bans differs from clippy.toml beyond its effect entries." >&2
        mkdir -p "$target"
        printf '%s\n' "$root_lines" > "$target/clippy-root.txt"
        printf '%s\n' "$crate_lines" > "$target/clippy-$crate.txt"
        diff "$target/clippy-root.txt" "$target/clippy-$crate.txt" >&2 || :
        printf 'clippy reads only the crate'"'"'s file for %s; restate the root file there.\n' "$crate" >&2
        exit 1
    fi
    crate_api_paths=$(sed -n 's/^ *{ path = "\([^"]*\)", reason = "effect:.*/\1/p' "$crate_bans" | sort)
    if [ "$(grep -c 'reason = "effect:' "$crate_bans")" -ne "$(printf '%s\n' "$crate_api_paths" | wc -l)" ]; then
        printf '%s\n' "effects: an effect: entry in $crate_bans is not one line of the form" \
            '  { path = "...", reason = "effect: ..." },' >&2
        exit 1
    fi
    if [ "$crate_api_paths" != "$api_paths" ]; then
        printf 'effects: %s effect entries disagree with %s\n' "$crate_bans" "$api_bans" >&2
        printf 'only in %s:\n%s\n' "$crate_bans" "$(minus "$crate_api_paths" "$api_paths")" >&2
        printf 'only in %s:\n%s\n' "$api_bans" "$(minus "$api_paths" "$crate_api_paths")" >&2
        exit 1
    fi
done

# Check 1, crates and std APIs for every pure library crate.
for crate in libpachinko record-queue; do
    tree=$(crate_tree -p "$crate")
    # Positive control: a tree that does not name the crate itself proves nothing.
    if ! printf '%s\n' "$tree" | grep -q "^$crate "; then
        printf '%s\n' "$tree" >&2
        printf 'effects: cargo tree did not list %s itself\n' "$crate" >&2
        exit 1
    fi
    hits=$(banned_in_tree "$tree")
    if [ -n "$hits" ]; then
        printf '%s\n' "$tree" >&2
        printf 'effects: %s depends on a banned crate:\n%s\nwant none; keep effects out of pure library crates\n' "$crate" "$hits" >&2
        exit 1
    fi

    # Check 1, std APIs. Three passes: with every feature, with none, and with
    # every feature in the release profile. The two lints are forbidden outright,
    # so an `#[allow]`, an `#[expect]` or a `[lints]` entry cannot silence a ban.
    for pass in all none release; do
        case $pass in
        all) set -- --all-features ;;
        none) set -- --no-default-features ;;
        release) set -- --all-features --release ;;
        esac
        run_clippy "$PWD/crates/$crate" -p "$crate" --all-targets "$@" -- \
            -F clippy::disallowed_methods -F clippy::disallowed_types
        hits=$(banned_in_clippy "$clippy_out")
        if [ -n "$hits" ] || [ "$clippy_status" -ne 0 ]; then
            printf '%s\n' "$clippy_out" >&2
            printf 'effects: clippy %s over %s exited %s, want 0\nbanned APIs used:\n%s\nwant none; keep effects out of pure library crates\n' \
                "$*" "$crate" "$clippy_status" "$hits" >&2
            exit 1
        fi
    done
done

# Check 2. The fixture is its own workspace, so the same commands reach it
# through --manifest-path. Clippy would find the root clippy.toml for it, so the
# libpachinko file is named outright.
tree=$(crate_tree --manifest-path "$fixture/Cargo.toml")
# Every package in the tree but the fixture and wrapper, unfiltered by the ban
# list, so a name deleted from the list still shows here.
got=$(printf '%s\n' "$tree" | awk 'NF && $1 != "effects-violation" && $1 != "wrapper" { print $1 }' | sort)
if [ "$got" != "$crate_names" ]; then
    printf '%s\n' "$tree" >&2
    printf 'effects: the crate probe did not see each banned crate exactly once\ncrates banned:\n%s\ncrates seen:\n%s\n' \
        "$crate_names" "$got" >&2
    printf '%s\n' "update $fixture/Cargo.toml and its deps/ stubs together with banned_crates in scripts/check-effects.sh" >&2
    exit 1
fi
# The same tree through the matcher check 1 decides with, which must find them all.
hits=$(banned_in_tree "$tree")
if [ "$hits" != "$crate_names" ]; then
    printf 'effects: the crate matcher check 1 uses missed a banned crate in the probe\nmissed:\n%s\n' \
        "$(minus "$crate_names" "$hits")" >&2
    printf '%s\n' 'the defect is in scripts/check-effects.sh; fix the crate matcher rather than weakening a ban' >&2
    exit 1
fi
inventory=$(sed -n 's|^fn .* // ban: ||p' "$fixture/src/lib.rs" | tr ' ' '\n' | awk 'NF' | sort)
if [ "$inventory" != "$api_paths" ]; then
    printf 'effects: the fixture'"'"'s // ban: tags and the effect entries in %s disagree\n' "$api_bans" >&2
    printf 'tagged, not in %s:\n%s\n' "$api_bans" "$(minus "$inventory" "$api_paths")" >&2
    printf 'in %s, not tagged:\n%s\n' "$api_bans" "$(minus "$api_paths" "$inventory")" >&2
    printf '%s\n' 'add or remove the break and its // ban: tag together with the ban on one line starting "fn "; never weaken a break' >&2
    exit 1
fi
run_clippy "$PWD/crates/libpachinko" --manifest-path "$fixture/Cargo.toml" --all-features
got=$(disallowed_in_clippy "$clippy_out")
if [ "$clippy_status" -ne 0 ] || [ "$got" != "$inventory" ]; then
    printf '%s\n' "$clippy_out" >&2
    printf 'effects: the API probe exited %s, want 0, and must fire every ban exactly once\n' "$clippy_status" >&2
    printf 'silent:\n%s\n' "$(minus "$inventory" "$got")" >&2
    printf 'fired more than once:\n%s\n' "$(printf '%s\n' "$got" | uniq -d)" >&2
    if [ "$clippy_status" -ne 0 ]; then
        printf '%s\n' 'the fixture did not compile: either a ban names an API unstable on the pinned toolchain or the fixture has an error' >&2
    elif [ -z "$got" ]; then
        printf '%s\n' 'nothing fired: a lint cap or -A warnings in RUSTFLAGS, CARGO_ENCODED_RUSTFLAGS' \
            'or a cargo config rustflags entry is hiding every finding; remove the lint cap, not a ban' >&2
    else
        printf '%s\n' "fix the break in $fixture/src/lib.rs so each ban fires once; never weaken a break to quiet the probe" >&2
    fi
    exit 1
fi
# The same output through the matcher checks 1 and 3 decide with, which must see
# every ban.
hits=$(banned_in_clippy "$clippy_out")
if [ "$hits" != "$inventory" ]; then
    printf 'effects: the API matcher checks 1 and 3 use missed a ban the probe fired\nmissed:\n%s\n' \
        "$(minus "$inventory" "$hits")" >&2
    printf '%s\n' 'the defect is in scripts/check-effects.sh; fix the API matcher rather than weakening a ban' >&2
    exit 1
fi

# Check 3. pachinko is linted with the root clippy.toml, as gate 6 lints it, and
# may use every effect. --no-deps keeps libpachinko, which check 1 covers, out of
# this run's findings. The crate bans need no such check: `-p` scopes them by
# construction.
run_clippy '' -p pachinko --all-targets --all-features --no-deps
hits=$(banned_in_clippy "$clippy_out")
if [ -n "$hits" ] || [ "$clippy_status" -ne 0 ]; then
    printf '%s\n' "$clippy_out" >&2
    printf 'effects: clippy over pachinko exited %s, want 0\nstd-API bans fired:\n%s\nwant none: the bans are for pure library crates alone\n' \
        "$clippy_status" "$hits" >&2
    exit 1
fi

printf 'effects: libpachinko and record-queue name none of %s banned crates and use none of %s banned std APIs;\n' \
    "$(printf '%s\n' "$crate_names" | wc -l | tr -d ' ')" "$(printf '%s\n' "$api_paths" | wc -l | tr -d ' ')"
printf '%s\n' 'effects: the fixture trips every ban exactly once, and pachinko trips none.'
