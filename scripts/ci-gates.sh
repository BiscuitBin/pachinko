#!/bin/sh
# Parallel CI gate runner and detached background-task helper.
#
# Subcommands:
#   start-bg <state_dir> <gate>        Launch a known gate detached from this step.
#   wait-bg  <state_dir> <gate>        Wait for a detached gate and report its result.
#   run      <state_dir> [bg_gate ...] Run all parallel CI tracks, wait for detached
#                                      gates, print grouped logs (failures last) and
#                                      a summary table, and exit non-zero on failure.
#   collect  <state_dir> <gate ...>    Report results for already-finished gates.
#
# Takes no secrets. Unknown gate names, missing or malformed status files, signal
# exits (>128), and non-zero exits all fail.
set -eu

is_known_gate() {
    case "$1" in
        toolchain | image | lint | lock-check | clippy | features | test | \
            test-doc-default | snapshots-check | doc | metrics | deny | \
            script-tests | effects | public-api | coverage)
            return 0
            ;;
        *)
            return 1
            ;;
    esac
}

require_known_gate() {
    if ! is_known_gate "$1"; then
        printf 'ci-gates: unknown gate: %s\n' "$1" >&2
        exit 2
    fi
}

run_gate_cmd() {
    case "$1" in
        toolchain)
            rustup toolchain install
            ;;
        image)
            docker build --platform linux/amd64 --tag pachinko:dev . &&
                docker run --rm pachinko:dev
            ;;
        lint)
            just lint
            ;;
        lock-check)
            just lock-check
            ;;
        clippy)
            just clippy
            ;;
        features)
            just features
            ;;
        test)
            just test
            ;;
        test-doc-default)
            just test-doc-default
            ;;
        snapshots-check)
            just snapshots-check
            ;;
        doc)
            just doc
            ;;
        metrics)
            just metrics
            ;;
        deny)
            just deny
            ;;
        script-tests)
            python -B -m unittest discover -s tests/scripts
            ;;
        effects)
            just effects
            ;;
        public-api)
            just public-api
            ;;
        coverage)
            coverage_rc=0
            just coverage || coverage_rc=$?
            # Remove cargo-llvm-cov's instrumented build directory once lcov.info
            # has been written, so rust-cache never saves it with the plain build.
            rm -rf target/llvm-cov-target
            return "$coverage_rc"
            ;;
        *)
            printf 'ci-gates: unknown gate: %s\n' "$1" >&2
            return 2
            ;;
    esac
}

ensure_job_start() {
    start_dir=$1
    if [ ! -f "$start_dir/job.start" ]; then
        date +%s > "$start_dir/job.start.tmp"
        mv "$start_dir/job.start.tmp" "$start_dir/job.start"
    fi
}

exec_gate() {
    exec_dir=$1
    exec_name=$2
    require_known_gate "$exec_name"

    mkdir -p "$exec_dir"
    ensure_job_start "$exec_dir"

    printf '%s\n' "$$" > "$exec_dir/$exec_name.pid.tmp"
    mv "$exec_dir/$exec_name.pid.tmp" "$exec_dir/$exec_name.pid"

    date +%s > "$exec_dir/$exec_name.start"
    exec_rc=0
    run_gate_cmd "$exec_name" || exec_rc=$?
    date +%s > "$exec_dir/$exec_name.end"

    printf '%s\n' "$exec_rc" > "$exec_dir/$exec_name.status.tmp"
    mv "$exec_dir/$exec_name.status.tmp" "$exec_dir/$exec_name.status"
    return "$exec_rc"
}

start_bg() {
    bg_dir=$1
    bg_name=$2
    require_known_gate "$bg_name"

    mkdir -p "$bg_dir"
    ensure_job_start "$bg_dir"

    rm -f \
        "$bg_dir/$bg_name.pid" \
        "$bg_dir/$bg_name.pid.tmp" \
        "$bg_dir/$bg_name.start" \
        "$bg_dir/$bg_name.end" \
        "$bg_dir/$bg_name.status" \
        "$bg_dir/$bg_name.status.tmp" \
        "$bg_dir/$bg_name.log"

    if command -v setsid >/dev/null 2>&1; then
        nohup setsid sh "$0" _exec-gate "$bg_dir" "$bg_name" \
            </dev/null >"$bg_dir/$bg_name.log" 2>&1 &
    else
        nohup sh "$0" _exec-gate "$bg_dir" "$bg_name" \
            </dev/null >"$bg_dir/$bg_name.log" 2>&1 &
    fi

    # Wait briefly for the detached worker to write its own PID file so
    # wait-bg always sees a live PID even if setsid forked.
    bg_tries=0
    while [ ! -f "$bg_dir/$bg_name.pid" ] && [ ! -f "$bg_dir/$bg_name.status" ]; do
        bg_tries=$((bg_tries + 1))
        if [ "$bg_tries" -ge 100 ]; then
            printf 'ci-gates: background gate %s did not start\n' "$bg_name" >&2
            exit 1
        fi
        sleep 0.05 2>/dev/null || sleep 1
    done
}

is_integer() {
    case "$1" in
        '' | *[!0-9]*)
            return 1
            ;;
        *)
            return 0
            ;;
    esac
}

wait_detached() {
    wait_dir=$1
    wait_name=$2
    require_known_gate "$wait_name"

    if [ -f "$wait_dir/$wait_name.status" ]; then
        return 0
    fi
    if [ ! -f "$wait_dir/$wait_name.pid" ]; then
        return 0
    fi

    wait_pid=$(cat "$wait_dir/$wait_name.pid" 2>/dev/null || true)
    if ! is_integer "$wait_pid" || [ "$wait_pid" -eq 0 ]; then
        return 0
    fi

    while [ ! -f "$wait_dir/$wait_name.status" ]; do
        if ! kill -0 "$wait_pid" 2>/dev/null; then
            break
        fi
        sleep 0.2 2>/dev/null || sleep 1
    done
}

# Sets global variables: gate_ok (0 or 1), gate_detail, gate_secs,
# gate_start_rel, gate_end_rel.
inspect_gate() {
    check_dir=$1
    check_name=$2
    check_job_start=$3

    gate_ok=1
    gate_detail='missing status'
    gate_secs='-'
    gate_start_rel='-'
    gate_end_rel='-'

    if [ -f "$check_dir/$check_name.start" ]; then
        check_start=$(cat "$check_dir/$check_name.start" 2>/dev/null || true)
        if is_integer "$check_start" && is_integer "$check_job_start"; then
            gate_start_rel="+$((check_start - check_job_start))s"
        fi
        if [ -f "$check_dir/$check_name.end" ]; then
            check_end=$(cat "$check_dir/$check_name.end" 2>/dev/null || true)
            if is_integer "$check_start" && is_integer "$check_end"; then
                gate_secs=$((check_end - check_start))
                if is_integer "$check_job_start"; then
                    gate_end_rel="+$((check_end - check_job_start))s"
                fi
            fi
        fi
    fi

    if [ ! -f "$check_dir/$check_name.status" ]; then
        gate_ok=1
        gate_detail='missing status'
        return 0
    fi

    check_raw=$(cat "$check_dir/$check_name.status" 2>/dev/null || true)
    if ! is_integer "$check_raw"; then
        gate_ok=1
        gate_detail="invalid status (${check_raw})"
        return 0
    fi

    if [ "$check_raw" -eq 0 ]; then
        gate_ok=0
        gate_detail='PASS'
    elif [ "$check_raw" -gt 128 ]; then
        gate_ok=1
        gate_detail="signal $((check_raw - 128)) (exit ${check_raw})"
    else
        gate_ok=1
        gate_detail="exit ${check_raw}"
    fi
}

print_gate_group() {
    group_dir=$1
    group_name=$2
    group_header=$3

    printf '::group::%s\n' "$group_header"
    if [ -f "$group_dir/$group_name.log" ]; then
        cat "$group_dir/$group_name.log"
        printf '\n'
    else
        printf '(no log output for %s)\n' "$group_name"
    fi
    printf '::endgroup::\n'
}

collect_gates() {
    collect_dir=$1
    shift

    for collect_name do
        require_known_gate "$collect_name"
    done

    collect_job_start=''
    if [ -f "$collect_dir/job.start" ]; then
        collect_job_start=$(cat "$collect_dir/job.start" 2>/dev/null || true)
    fi

    collect_failed=0

    # Pass 1: print passing gates first.
    for collect_name do
        inspect_gate "$collect_dir" "$collect_name" "$collect_job_start"
        if [ "$gate_ok" -eq 0 ]; then
            print_gate_group "$collect_dir" "$collect_name" "$collect_name (PASS, ${gate_secs}s)"
        fi
    done

    # Pass 2: print failing gates last, with ::error:: annotations.
    for collect_name do
        inspect_gate "$collect_dir" "$collect_name" "$collect_job_start"
        if [ "$gate_ok" -ne 0 ]; then
            collect_failed=1
            print_gate_group "$collect_dir" "$collect_name" "$collect_name (FAIL: ${gate_detail}, ${gate_secs}s)"
            printf '::error::Gate %s failed (%s)\n' "$collect_name" "$gate_detail"
        fi
    done

    # Summary table of gate, seconds, and status (plus TEMP-TIMING relative window).
    printf '\n%-18s %7s  %-24s %s\n' 'Gate' 'Seconds' 'Status' 'Window (TEMP-TIMING)'
    printf '%-18s %7s  %-24s %s\n' '------------------' '-------' '------------------------' '--------------------'
    for collect_name do
        inspect_gate "$collect_dir" "$collect_name" "$collect_job_start"
        if [ "$gate_ok" -eq 0 ]; then
            collect_status='PASS'
        else
            collect_status="FAIL (${gate_detail})"
        fi
        printf '%-18s %7s  %-24s %s..%s\n' \
            "$collect_name" "$gate_secs" "$collect_status" "$gate_start_rel" "$gate_end_rel"
    done

    return "$collect_failed"
}

run_track() {
    track_dir=$1
    track_name=$2
    shift 2

    date +%s > "$track_dir/track-$track_name.start"
    track_fail=0
    for track_gate do
        exec_gate "$track_dir" "$track_gate" >"$track_dir/$track_gate.log" 2>&1 || track_fail=1
    done
    date +%s > "$track_dir/track-$track_name.end"
    return "$track_fail"
}

run_all() {
    run_dir=$1
    shift

    for extra_gate do
        require_known_gate "$extra_gate"
    done

    mkdir -p "$run_dir"
    ensure_job_start "$run_dir"

    # Clean any stale gate files for the four in-step tracks.
    for clean_gate in lint lock-check clippy features test test-doc-default \
        snapshots-check doc metrics deny script-tests effects public-api coverage; do
        rm -f \
            "$run_dir/$clean_gate.pid" \
            "$run_dir/$clean_gate.pid.tmp" \
            "$run_dir/$clean_gate.start" \
            "$run_dir/$clean_gate.end" \
            "$run_dir/$clean_gate.status" \
            "$run_dir/$clean_gate.status.tmp" \
            "$run_dir/$clean_gate.log"
    done

    run_track "$run_dir" lint lint &
    pid_lint=$!

    run_track "$run_dir" rust lock-check clippy features test test-doc-default snapshots-check doc &
    pid_rust=$!

    run_track "$run_dir" isolated metrics deny script-tests effects public-api &
    pid_isolated=$!

    run_track "$run_dir" coverage coverage &
    pid_coverage=$!

    track_failed=0
    for track_pid in "$pid_lint" "$pid_rust" "$pid_isolated" "$pid_coverage"; do
        track_rc=0
        wait "$track_pid" || track_rc=$?
        if [ "$track_rc" -ne 0 ]; then
            track_failed=1
        fi
    done

    for extra_gate do
        wait_detached "$run_dir" "$extra_gate"
    done

    collect_rc=0
    collect_gates "$run_dir" \
        lint \
        lock-check clippy features test test-doc-default snapshots-check doc \
        metrics deny script-tests effects public-api \
        coverage \
        "$@" || collect_rc=$?

    # TEMP-TIMING: print start/end seconds for each track.
    run_job_start=$(cat "$run_dir/job.start" 2>/dev/null || true)
    printf '\nTEMP-TIMING track windows:\n'
    for timing_track in lint rust isolated coverage; do
        timing_start=$(cat "$run_dir/track-$timing_track.start" 2>/dev/null || true)
        timing_end=$(cat "$run_dir/track-$timing_track.end" 2>/dev/null || true)
        if is_integer "$timing_start" && is_integer "$timing_end" && is_integer "$run_job_start"; then
            printf '  track %-10s +%ss..+%ss (%ss)\n' \
                "$timing_track" "$((timing_start - run_job_start))" "$((timing_end - run_job_start))" "$((timing_end - timing_start))"
        else
            printf '  track %-10s (missing timing)\n' "$timing_track"
        fi
    done

    if [ "$collect_rc" -ne 0 ] || [ "$track_failed" -ne 0 ]; then
        return 1
    fi
    return 0
}

usage() {
    printf '%s\n' \
        'Usage:' \
        '  ci-gates.sh start-bg <state_dir> <gate>' \
        '  ci-gates.sh wait-bg  <state_dir> <gate>' \
        '  ci-gates.sh run      <state_dir> [bg_gate ...]' \
        '  ci-gates.sh collect  <state_dir> <gate ...>' >&2
    exit 2
}

if [ "$#" -lt 2 ]; then
    usage
fi

cmd=$1
shift

case "$cmd" in
    _exec-gate)
        [ "$#" -eq 2 ] || usage
        exec_gate "$1" "$2"
        ;;
    start-bg)
        [ "$#" -eq 2 ] || usage
        start_bg "$1" "$2"
        ;;
    wait-bg)
        [ "$#" -eq 2 ] || usage
        wait_detached "$1" "$2"
        collect_gates "$1" "$2"
        ;;
    run)
        [ "$#" -ge 1 ] || usage
        run_all "$@"
        ;;
    collect)
        [ "$#" -ge 2 ] || usage
        collect_gates "$@"
        ;;
    *)
        printf 'ci-gates: unknown subcommand: %s\n' "$cmd" >&2
        usage
        ;;
esac
