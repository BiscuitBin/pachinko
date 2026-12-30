#!/bin/sh
# Parallel CI gate runner, detached background-task helper, and toolchain verifier.
#
# Subcommands:
#   cache-env                          Print cache metadata (image-os, toolchain paths).
#   prune-toolchain                    Remove share/doc and share/man from pinned toolchain.
#   verify-toolchain                   Prove pinned toolchain and components offline;
#                                      uninstall, reinstall, and re-prove on failure.
#   start-bg <state_dir> <gate>        Launch a known gate detached from this step.
#   wait-bg  <state_dir> <gate>        Wait for a detached gate and report its result.
#   run      <state_dir>               Run all parallel CI tracks, require detached
#                                      image gate, print grouped logs (failures last)
#                                      and a summary table, and exit non-zero on failure.
#   collect  <state_dir> <gate ...>    Report results for already-finished gates.
#
# Takes no secrets. Unknown gate names, missing or malformed status files, signal
# exits (>128), and non-zero exits all fail.
set -eu

# Hook split out of `just lint` onto its own track. Both `lint-other` (via
# PREK_SKIP) and `lint-markdownlint` (tracked and untracked passes) read this
# single list so the skipped set and separately run set cannot drift.
LINT_SPLIT_HOOKS='markdownlint-cli2'

is_known_gate() {
    case "$1" in
        toolchain | image | lint | lint-markdownlint | lint-other | lock-check | \
            clippy | features | test | test-doc-default | snapshots-check | doc | \
            metrics | deny | script-tests | effects | public-api | coverage)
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

now_tenths() {
    raw_time=$(date +%s%N 2>/dev/null || true)
    case "$raw_time" in
        '' | *[!0-9]*)
            printf '%s0\n' "$(date +%s)"
            ;;
        *)
            printf '%s\n' "${raw_time%????????}"
            ;;
    esac
}

fmt_tenths() {
    tenths_val=$1
    if [ "$tenths_val" -lt 0 ]; then
        tenths_val=0
    fi
    printf '%s.%s' "$((tenths_val / 10))" "$((tenths_val % 10))"
}

run_prek_untracked_hook() {
    untracked_hook=$1
    untracked_list=$(mktemp)
    if ! git ls-files -z --others --exclude-standard >"$untracked_list"; then
        rm -f "$untracked_list"
        return 1
    fi
    if [ ! -s "$untracked_list" ]; then
        rm -f "$untracked_list"
        return 0
    fi
    untracked_rc=0
    xargs -0 sh -c '
        hook=$1
        shift
        bad=0
        count=$#
        for file do
            case "$file" in
                -*) printf "%s\n" "untracked path begins with -: $file" >&2; bad=1 ;;
                *) set -- "$@" "$file" ;;
            esac
        done
        shift "$count"
        if [ "$#" -gt 0 ]; then
            env -u PREK_SKIP prek run --config .pre-commit-config.yaml "$hook" --files "$@" || bad=1
        fi
        exit "$bad"
    ' _ "$untracked_hook" <"$untracked_list" || untracked_rc=$?
    rm -f "$untracked_list"
    return "$untracked_rc"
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
        lint-markdownlint)
            env -u PREK_SKIP prek run --all-files "$LINT_SPLIT_HOOKS" &&
                run_prek_untracked_hook "$LINT_SPLIT_HOOKS"
            ;;
        lint-other)
            PREK_SKIP="$LINT_SPLIT_HOOKS" just lint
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

# Sets tc_rustup_home, tc_pin, tc_host, tc_name, tc_dir, tc_hash.
toolchain_info() {
    tc_rustup_home="${RUSTUP_HOME:-$HOME/.rustup}"
    tc_pin=$(sed -n 's/^channel = "\(.*\)"$/\1/p' rust-toolchain.toml)
    if [ -z "$tc_pin" ]; then
        printf 'ci-gates: could not read channel from rust-toolchain.toml\n' >&2
        exit 1
    fi
    tc_host=$(cd / && RUSTUP_AUTO_INSTALL=0 rustc -vV 2>/dev/null | sed -n 's/^host: //p' || true)
    if [ -z "$tc_host" ]; then
        case "$(uname -s):$(uname -m)" in
            Linux:x86_64) tc_host='x86_64-unknown-linux-gnu' ;;
            Linux:aarch64) tc_host='aarch64-unknown-linux-gnu' ;;
            Darwin:arm64) tc_host='aarch64-apple-darwin' ;;
            Darwin:x86_64) tc_host='x86_64-apple-darwin' ;;
            *)
                printf 'ci-gates: could not determine Rust host triple\n' >&2
                exit 1
                ;;
        esac
    fi
    tc_name="${tc_pin}-${tc_host}"
    tc_dir="${tc_rustup_home}/toolchains/${tc_name}"
    tc_hash="${tc_rustup_home}/update-hashes/${tc_name}"
}

cache_env() {
    toolchain_info
    image_os="${ImageOS:-}"
    if [ -z "$image_os" ] && [ -f /etc/os-release ]; then
        os_id=$(sed -n 's/^ID=//p' /etc/os-release | tr -d '"' | head -n 1)
        os_ver=$(sed -n 's/^VERSION_ID=//p' /etc/os-release | tr -d '"' | head -n 1)
        if [ -n "$os_id" ] && [ -n "$os_ver" ]; then
            image_os="${os_id}-${os_ver}"
        fi
    fi
    if [ -z "$image_os" ]; then
        image_os=$(uname -s)
    fi
    printf 'image-os=%s\n' "$image_os"
    printf 'toolchain-name=%s\n' "$tc_name"
    printf 'toolchain-dir=%s\n' "$tc_dir"
    printf 'toolchain-hash=%s\n' "$tc_hash"
}

prune_toolchain() {
    toolchain_info
    rm -rf "$tc_dir/share/doc" "$tc_dir/share/man"
}

prove_toolchain() {
    RUSTUP_AUTO_INSTALL=0 just check-toolchain || return 1
    RUSTUP_AUTO_INSTALL=0 rustc --version || return 1
    RUSTUP_AUTO_INSTALL=0 cargo --version || return 1
    RUSTUP_AUTO_INSTALL=0 rustfmt --version || return 1
    RUSTUP_AUTO_INSTALL=0 clippy-driver --version || return 1
    RUSTUP_AUTO_INSTALL=0 rustdoc --version || return 1
    prove_sysroot=$(RUSTUP_AUTO_INSTALL=0 rustc --print sysroot) || return 1
    prove_vv=$(RUSTUP_AUTO_INSTALL=0 rustc -vV) || return 1
    prove_host=$(printf '%s\n' "$prove_vv" | sed -n 's/^host: //p')
    [ -n "$prove_sysroot" ] && [ -n "$prove_host" ] || return 1
    "$prove_sysroot/lib/rustlib/$prove_host/bin/llvm-profdata" --version || return 1
}

verify_toolchain() {
    if prove_toolchain; then
        return 0
    fi
    printf 'ci-gates: toolchain check failed; uninstalling and reinstalling pinned toolchain\n' >&2
    toolchain_info
    rustup toolchain uninstall "$tc_name" || true
    rm -rf "$tc_dir" "$tc_hash"
    just install-toolchain
    rm -rf "$tc_dir/share/doc" "$tc_dir/share/man"
    prove_toolchain
}

ensure_job_start() {
    start_dir=$1
    if [ ! -f "$start_dir/job.start" ]; then
        now_tenths > "$start_dir/job.start.tmp"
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

    now_tenths > "$exec_dir/$exec_name.start"
    exec_rc=0
    run_gate_cmd "$exec_name" || exec_rc=$?
    now_tenths > "$exec_dir/$exec_name.end"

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
        if [ "$bg_tries" -ge 200 ]; then
            printf 'ci-gates: background gate %s did not start\n' "$bg_name" >&2
            exit 1
        fi
        sleep 0.02 2>/dev/null || sleep 1
    done
}

read_line() {
    read_val=''
    if [ -f "$1" ]; then
        IFS= read -r read_val < "$1" || true
    fi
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

    read_line "$wait_dir/$wait_name.pid"
    wait_pid=$read_val
    if ! is_integer "$wait_pid" || [ "$wait_pid" -eq 0 ]; then
        return 0
    fi

    while [ ! -f "$wait_dir/$wait_name.status" ]; do
        if ! kill -0 "$wait_pid" 2>/dev/null; then
            break
        fi
        sleep 0.05 2>/dev/null || sleep 1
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
        read_line "$check_dir/$check_name.start"
        check_start=$read_val
        if is_integer "$check_start" && is_integer "$check_job_start"; then
            gate_start_rel="+$(fmt_tenths "$((check_start - check_job_start))")s"
        fi
        if [ -f "$check_dir/$check_name.end" ]; then
            read_line "$check_dir/$check_name.end"
            check_end=$read_val
            if is_integer "$check_start" && is_integer "$check_end"; then
                gate_secs=$(fmt_tenths "$((check_end - check_start))")
                if is_integer "$check_job_start"; then
                    gate_end_rel="+$(fmt_tenths "$((check_end - check_job_start))")s"
                fi
            fi
        fi
    fi

    if [ ! -f "$check_dir/$check_name.status" ]; then
        gate_ok=1
        gate_detail='missing status'
        return 0
    fi

    read_line "$check_dir/$check_name.status"
    check_raw=$read_val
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

    read_line "$collect_dir/job.start"
    collect_job_start=$read_val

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

    # Summary table of gate, seconds, status, and TEMP-TIMING start/end window.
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

    now_tenths > "$track_dir/track-$track_name.start"
    track_fail=0
    for track_gate do
        exec_gate "$track_dir" "$track_gate" >"$track_dir/$track_gate.log" 2>&1 || track_fail=1
    done
    now_tenths > "$track_dir/track-$track_name.end"
    return "$track_fail"
}

run_all() {
    run_dir=$1

    mkdir -p "$run_dir"
    ensure_job_start "$run_dir"

    # Clean any stale gate files for the in-step tracks (never touch detached `image`).
    for clean_gate in \
        lint-markdownlint \
        lint-other lock-check metrics deny \
        clippy features test test-doc-default snapshots-check doc \
        effects public-api \
        coverage script-tests; do
        rm -f \
            "$run_dir/$clean_gate.pid" \
            "$run_dir/$clean_gate.pid.tmp" \
            "$run_dir/$clean_gate.start" \
            "$run_dir/$clean_gate.end" \
            "$run_dir/$clean_gate.status" \
            "$run_dir/$clean_gate.status.tmp" \
            "$run_dir/$clean_gate.log"
    done

    run_track "$run_dir" lint-markdownlint lint-markdownlint &
    pid_markdownlint=$!

    run_track "$run_dir" lint-other lint-other lock-check metrics deny &
    pid_lint_other=$!

    run_track "$run_dir" rust clippy features test test-doc-default snapshots-check doc &
    pid_rust=$!

    run_track "$run_dir" isolated effects public-api &
    pid_isolated=$!

    run_track "$run_dir" coverage coverage script-tests &
    pid_coverage=$!

    track_failed=0
    for track_pid in "$pid_markdownlint" "$pid_lint_other" "$pid_rust" "$pid_isolated" "$pid_coverage"; do
        track_rc=0
        wait "$track_pid" || track_rc=$?
        if [ "$track_rc" -ne 0 ]; then
            track_failed=1
        fi
    done

    # The detached `image` gate is always required; a run where it was never
    # started fails with missing status.
    wait_detached "$run_dir" image

    collect_rc=0
    collect_gates "$run_dir" \
        lint-markdownlint \
        lint-other lock-check metrics deny \
        clippy features test test-doc-default snapshots-check doc \
        effects public-api \
        coverage script-tests \
        image || collect_rc=$?

    # TEMP-TIMING: print start/end seconds for each track.
    run_job_start=$(cat "$run_dir/job.start" 2>/dev/null || true)
    printf '\nTEMP-TIMING track windows:\n'
    for timing_track in lint-markdownlint lint-other rust isolated coverage; do
        timing_start=$(cat "$run_dir/track-$timing_track.start" 2>/dev/null || true)
        timing_end=$(cat "$run_dir/track-$timing_track.end" 2>/dev/null || true)
        if is_integer "$timing_start" && is_integer "$timing_end" && is_integer "$run_job_start"; then
            printf '  track %-18s +%ss..+%ss (%ss)\n' \
                "$timing_track" \
                "$(fmt_tenths "$((timing_start - run_job_start))")" \
                "$(fmt_tenths "$((timing_end - run_job_start))")" \
                "$(fmt_tenths "$((timing_end - timing_start))")"
        else
            printf '  track %-18s (missing timing)\n' "$timing_track"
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
        '  ci-gates.sh cache-env' \
        '  ci-gates.sh prune-toolchain' \
        '  ci-gates.sh verify-toolchain' \
        '  ci-gates.sh start-bg <state_dir> <gate>' \
        '  ci-gates.sh wait-bg  <state_dir> <gate>' \
        '  ci-gates.sh run      <state_dir>' \
        '  ci-gates.sh collect  <state_dir> <gate ...>' >&2
    exit 2
}

if [ "$#" -lt 1 ]; then
    usage
fi

cmd=$1
shift

case "$cmd" in
    cache-env)
        [ "$#" -eq 0 ] || usage
        cache_env
        ;;
    prune-toolchain)
        [ "$#" -eq 0 ] || usage
        prune_toolchain
        ;;
    verify-toolchain)
        [ "$#" -eq 0 ] || usage
        verify_toolchain
        ;;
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
        [ "$#" -eq 1 ] || usage
        run_all "$1"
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
