#!/bin/sh
# Parallel CI gate runner: ci-gates.sh <track> [<track> ...]
# Each <track> is a comma-separated list of known gate names run sequentially;
# distinct tracks run in parallel. Prints each log in ::group:: (failures last
# with ::error::), then a table of gate, seconds and status. Takes no secrets.
set -eu

# Single source of truth for hooks skipped by `lint-other` because they run on
# `lint-markdownlint` (in job `markdown`) or as `fmt-check` / `deps-unused` (in `check`).
LINT_MARKDOWNLINT_HOOK='markdownlint-cli2'
LINT_CHECK_HOOKS='fmt-check,deps-unused'
LINT_SKIP_HOOKS="${LINT_MARKDOWNLINT_HOOK},${LINT_CHECK_HOOKS}"

is_known_gate() {
    case "$1" in
        lint-markdownlint | lint-other | script-tests | coverage | fmt-check | deps-unused | \
            lock-check | metrics | deny | clippy | features | test | test-doc-default | \
            snapshots-check | doc | effects | public-api) return 0 ;;
        *) return 1 ;;
    esac
}

is_integer() { case "$1" in '' | *[!0-9]*) return 1 ;; *) return 0 ;; esac; }

run_gate_cmd() {
    case "$1" in
        # A fresh CI checkout has no untracked files and check-clean proves it
        # at the end of the job, so the tracked pass is enough here.
        lint-markdownlint) env -u PREK_SKIP prek run --all-files "$LINT_MARKDOWNLINT_HOOK" ;;
        lint-other) PREK_SKIP="$LINT_SKIP_HOOKS" just lint ;;
        script-tests) python -B -m unittest discover -s tests/scripts ;;
        coverage)
            cov_rc=0; just coverage || cov_rc=$?
            # Delete cargo-llvm-cov's instrumented build once lcov.info is written
            # so rust-cache never saves it alongside the plain build.
            rm -rf target/llvm-cov-target
            return "$cov_rc" ;;
        fmt-check | deps-unused | lock-check | metrics | deny | clippy | features | test | \
            test-doc-default | snapshots-check | doc | effects | public-api) just "$1" ;;
        *) printf 'ci-gates: unknown gate: %s\n' "$1" >&2; return 2 ;;
    esac
}

run_track() {
    track_dir=$1; track_rest=$2; track_rc=0
    while [ -n "$track_rest" ]; do
        gate=${track_rest%%,*}; start_sec=$(date +%s); gate_rc=0
        run_gate_cmd "$gate" >"$track_dir/$gate.log" 2>&1 || gate_rc=$?
        printf '%s\n' "$(($(date +%s) - start_sec))" > "$track_dir/$gate.secs"
        printf '%s\n' "$gate_rc" > "$track_dir/$gate.status.tmp"
        mv "$track_dir/$gate.status.tmp" "$track_dir/$gate.status"
        [ "$gate_rc" -eq 0 ] || track_rc=1
        [ "$gate" = "$track_rest" ] && break
        track_rest=${track_rest#*,}
    done
    return "$track_rc"
}

inspect_gate() {
    gate_ok=1; gate_detail='missing status'; gate_secs='-'
    if [ -f "$1/$2.secs" ]; then
        IFS= read -r raw_secs < "$1/$2.secs" || true
        is_integer "$raw_secs" && gate_secs=$raw_secs
    fi
    [ -f "$1/$2.status" ] || return 0
    IFS= read -r raw_status < "$1/$2.status" || true
    if ! is_integer "$raw_status"; then gate_detail="invalid status (${raw_status})"
    elif [ "$raw_status" -eq 0 ]; then gate_ok=0; gate_detail='PASS'
    elif [ "$raw_status" -gt 128 ]; then gate_detail="signal $((raw_status - 128)) (exit ${raw_status})"
    else gate_detail="exit ${raw_status}"; fi
}

print_group() {
    printf '::group::%s\n' "$3"
    if [ -f "$1/$2.log" ]; then cat "$1/$2.log"; printf '\n'
    else printf '(no log output for %s)\n' "$2"; fi
    printf '::endgroup::\n'
}

collect_gates() {
    collect_dir=$1; shift; collect_failed=0
    for phase in pass fail table; do
        [ "$phase" = table ] && printf '\n%-18s %7s  %s\n%-18s %7s  %s\n' \
            'Gate' 'Seconds' 'Status' '------------------' '-------' '------------------------'
        for track do
            rest=$track
            while [ -n "$rest" ]; do
                gate=${rest%%,*}; inspect_gate "$collect_dir" "$gate"
                case "$phase:$gate_ok" in
                    pass:0) print_group "$collect_dir" "$gate" "$gate (PASS, ${gate_secs}s)" ;;
                    fail:1)
                        collect_failed=1
                        print_group "$collect_dir" "$gate" "$gate (FAIL: ${gate_detail}, ${gate_secs}s)"
                        printf '::error::Gate %s failed (%s)\n' "$gate" "$gate_detail" ;;
                    table:0) printf '%-18s %7s  %s\n' "$gate" "$gate_secs" 'PASS' ;;
                    table:1) printf '%-18s %7s  FAIL (%s)\n' "$gate" "$gate_secs" "$gate_detail" ;;
                esac
                [ "$gate" = "$rest" ] && break
                rest=${rest#*,}
            done
        done
    done
    return "$collect_failed"
}

validate_tracks() {
    for track do
        [ -n "$track" ] || { printf 'ci-gates: empty track\n' >&2; exit 2; }
        rest=$track
        while [ -n "$rest" ]; do
            gate=${rest%%,*}
            is_known_gate "$gate" || { printf 'ci-gates: unknown gate: %s\n' "$gate" >&2; exit 2; }
            [ "$gate" = "$rest" ] && break
            rest=${rest#*,}
        done
    done
}

[ "$#" -ge 1 ] || { printf 'Usage: ci-gates.sh <track> [<track> ...]\n' >&2; exit 2; }
if [ "$1" = '--collect' ]; then
    [ "$#" -ge 3 ] || { printf 'Usage: ci-gates.sh --collect <state_dir> <gate> ...\n' >&2; exit 2; }
    shift; collect_arg_dir=$1; shift
    validate_tracks "$@"; collect_gates "$collect_arg_dir" "$@"; exit $?
fi

validate_tracks "$@"
state_dir=$(mktemp -d)
trap 'rm -rf "$state_dir"' EXIT
pids=''
for track do
    run_track "$state_dir" "$track" &
    pids="${pids:+${pids},}$!"
done
track_failed=0
while [ -n "$pids" ]; do
    pid=${pids%%,*}; wait_rc=0; wait "$pid" || wait_rc=$?
    [ "$wait_rc" -eq 0 ] || track_failed=1
    [ "$pid" = "$pids" ] && break
    pids=${pids#*,}
done
collect_rc=0
collect_gates "$state_dir" "$@" || collect_rc=$?
[ "$collect_rc" -eq 0 ] && [ "$track_failed" -eq 0 ]
