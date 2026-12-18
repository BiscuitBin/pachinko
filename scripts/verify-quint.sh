#!/bin/sh
# just verify-quint [dir], just verify-quint-part <part> <receipts> [dir], and
# just verify-quint-join <receipts> [dir]: verify the Quint model in <dir>
# (default quint/), which holds pachinko.qnt, verify.txt, costs.txt
# and mutants/ (decisions 0022 and 0031). Not a gate in `just check`: in CI,
# each leg of `quint-part` runs `just verify-quint-part` and `quint` runs
# `just verify-quint-join`. `verify-quint` and `verify-quint-part` need
# `just install-quint`, `just install-apalache` and `just install-quint-evaluator`;
# `verify-quint-join` runs no `verify` and needs `just install-quint` alone.
# All three run offline.
#
# The runs (point 7 of QM03). Static checks first, so a broken list or patch
# fails in seconds, in this order. The directory's own files are checked
# (below) and the five fixed inputs hashed (Receipts, below).
# scripts/verify-quint-model.py reads the parsed model and lists its instances,
# rules, witnesses and properties; quint/verify.txt gives each instance its
# bound, its count of pass shards and its count of mutant shards; the properties
# are cut into each instance's pass shards by the measured costs in
# quint/costs.txt (decision 0031); and mutants/ is listed. A pass part
# and a witnesses part stop there and read no patch. The whole run, the join and
# every mutants part hash every patch, check each for a NUL byte and then its
# header, and cut each instance's mutants into their shards by the measured
# costs in quint/costs.txt (decision 0031). Last, each mutant's
# files, apply, cmp, typecheck and the property it names are checked: every
# patch in the whole run before the first run, only the shard's own patches in a
# mutants part, and none in the join, which applies no patch. Then, for each
# instance at its bound: the canary run (every property and Canary, which must
# be the one violated), the pass (one run per shard, its properties, `[ok]`) and
# one run per witness (`[observed]`). Then each instance's mutants on their
# patched copies, shard by shard. Every run is
#   FORCE_COLOR=0 just quint verify <file> --main=<instance> --init=init
#     --step=step --max-steps=<n> --verbosity=4
#     --server-endpoint=localhost:<P> <property flags>
# with the model first, since --invariants takes every word after it.
#
# The pass shards (QM15, decision 0031) and mutant shards (QM17, landed in T56;
# cut by cost under decision 0031).
# `<module> pass-shards=<n>` in verify.txt is the instance's pass count, 1
# without a line; `<module> mutant-shards=<n>` is its mutant shard count,
# defaulting to 1 only for an instance that has patches (an explicit
# `mutant-shards` line for an instance with no patch fails as more shards than
# patches, checked before cutting in the whole run, a mutants part and the join). Changing
# either shard count changes time and never the full roster checked. The
# helper's `cut --costs` deals the property list into `<n>` files by measured
# cost from `<dir>/costs.txt` (dearest first then source order, each
# to the lightest shard then lowest number, with any unmeasured property
# counting as the dearest listed property row, and each shard written in source
# order), so no shard is listed by hand (decision 0031); `cut --slugs --costs`
# deals an instance's sorted mutant slugs into `<n>` files the same way from
# `<dir>/costs.txt` (dearest first then sorted slug order, to the lightest shard
# then lowest number, each shard written in sorted slug order, with any
# unmeasured mutant counting as the dearest listed mutant row of that instance,
# or 1 if that instance has none).
# Its `partition` then refuses the files unless every item is in exactly one.
# Both run in the static checks, once per instance. Each pass shard's line of
# the roster and the arguments of its run are read from its file, the one
# `partition` read, and from nowhere else. Apalache must check as many state
# invariants as each run names: a shard's own count, and every property and
# Canary for the canary run. The pass shards as run must add up to the property
# list. Each pass run that holds leaves the names it was given, from its own
# arguments, in a file, and in the whole run `partition` reads those files after
# the instance's last shard: every property was named in exactly one run that
# held. The canary run is never cut: it names every property.
#
# Parts, receipts and the join (QM16, points 1, 2, 3 and 7; QM17; T67).
# - Parts: for each instance, `<instance>.pass-<k>of<N>` (whole canary first
#   if this process has not yet run it for that instance, then pass shard k of
#   N), `<instance>.witnesses` (every witness of the instance, no canary), and
#   `<instance>.mutants-<k>of<M>` (shard k of M of the sorted slugs whose header
#   names the instance, no canary and no pass; an instance no patch names has no
#   mutants part).
# - Canary (point 2): runs once per process before the first pass run of each
#   instance in that process, so no pass is trusted on an install that never
#   reported a violation through that instance.
# - Mutant catches across processes (point 3): in the whole run the pass holds
#   before any mutant runs; across separate processes a mutant's catch rests on
#   the join, which proves every property held on the unchanged model at the
#   instance's bound and every mutant ran on its patch. A part prints
#   `a receipt, not a verdict`, never `verified in`.
# - Receipts (point 7): a plain text file written last and whole, atomically
#   without overwriting an existing entry, only after every run of the process
#   passed. A part writes `<receipts>/<part>.receipt`; the whole run writes
#   `whole.receipt` in its temporary directory and runs the same join over it.
#   Lines: `verify-quint-receipt 2`, `model <sha256>`, `bounds <sha256>`,
#   `costs <sha256>`, `runner <sha256>`, `helper <sha256>`, then one or more
#   `part <name>` sections (`canary`, `pass`, `witness`, `mutant` lines under
#   the part that ran them; a `pass` line carries the exact names given to its
#   run), and `seconds <n>` last. The five fixed digests (`model`, `bounds`,
#   `costs`, `runner`, `helper`) are taken before `quint parse` and before
#   `verify.txt` or `costs.txt` is read, and every patch is hashed
#   before `read_mutant_headers` reads it (pass and witnesses parts still read
#   no patch). Just before every `write-receipt` (part and whole) and before
#   the join prints its verdict, `recheck_inputs` computes the five fixed
#   digests again, and in the whole run, in a mutants part and in the join it
#   also re-computes the digests of the patches used and (last) lists
#   `mutants/` again; if any file or directory listing has by then changed,
#   disappeared or stopped being a regular file, the recipe fails naming that
#   file or directory and writes no receipt or verdict. An edit made and undone
#   during a run stays accepted, by ruling. An edit made after its file's last
#   recheck is not seen: the receipt or verdict speaks for the bytes hashed at
#   the start. A failed or interrupted process leaves no receipt: if a part
#   fails or is signaled after publishing, it removes its own receipt and
#   reports if removal fails, without touching a pre-existing receipt. A receipt
#   is the recipe's own statement, not proof against hand-forging.
# - Join (point 1): runs the static checks of the model, the bounds, the
#   costs table and each patch's header (and NUL check) itself, derives
#   every expected part and run from them (never from a receipt), and checks in
#   fixed order: (0) directory and receipt syntax, failing first on any unknown
#   line kind; (1) model, bounds, costs, runner and helper digests and each
#   run's instance bound; (5) parts: no foreign part, none missing, none twice;
#   (2) pass lines partition the properties per instance; (3) every receipt
#   with a pass line for an instance holds its canary with p + 1 checked; (4)
#   every witness of every instance once, and every patch of mutants/ once with
#   matching instance, property and SHA-256; (7) each part holds only its own
#   results (pass names in exact shard order; a receipt's canary for an
#   instance under its first pass part and before its pass line; each mutants
#   part holds only its own shard's slugs); (6) total run count equals one
#   canary per receipt with a pass line per instance, plus pass shards,
#   witnesses and mutants; and rechecks the five fixed digests, every patch
#   digest and (last) the `mutants/` listing before printing the closing
#   summary and `verified in`.
#
# The directory is refused if it is itself a symbolic link, and so are
# verify.txt and costs.txt; a patch is refused if it holds a NUL byte
# (checked across all patches in read_mutant_headers, shared by every mutants
# part, the whole run and the join); mutants/ may hold no entry that is not a
# regular *.patch file.
#
# A mutant is caught by its named property (point 2 of QM03) only if: its
# header names one instance the model has and one property it checks, never
# Canary; the patch touches quint/pachinko.qnt alone, applies with exact
# context under a neutral Git configuration, changes the copy, which typechecks
# and defines the named property as the model does; and its run exits 1 with
# `[violation] Found an issue`, `error: found a counterexample`, no
# `error: reached a deadlock`, and one cross-mark line, naming that property.
# The set of mutants is the directory: every *.patch under mutants/, and zero
# fails.
#
# The server (point 4 of QM03). Before every run the OS assigns a free loopback
# port P (a bind to 127.0.0.1 port 0); a P of 8822, the port of runs by hand,
# is refused, so the recipe never uses 8822. P is probed on 127.0.0.1, ::1 and
# every address localhost resolves to, and must be free; an address off
# loopback fails before anything connects to it. Straight after every run,
# before waiting for P or running the launch check, `server_up` fails the run
# if its log holds Apalache's `Error while starting Apalache server: Failed to
# bind to address` (advising to run the recipe again, with no retry), any other
# `Error while starting Apalache server:` (failed while starting), or Quint's
# `Apalache server exited with code <n|null>, exiting as well` (exited before
# the run ended); `server_up` joins the branches without a control through the
# recipe and is smoked apart from it. Otherwise, before the launch check and
# any caller read the log, P must be free again within one monotonic deadline
# 10 s away, and the log must hold exactly one each of Quint's `No running
# Apalache server found, launching...`, `Launching Apalache server on
# localhost:<P>` and `Started Apalache server on pid=<n>`, and Apalache's `The
# Apalache server is running on port <P>. Press Ctrl-C to stop.`, and no
# `Connecting with existing Apalache server`. What stays open: Quint's
# connection is not tied to the process it spawned, and Apalache prints its
# line before it binds, so a listener that takes P between the probe and the
# spawned server's bind can answer the run; a spawned server that reports it
# could not bind now fails the run under that name rather than as a missing
# result, while the recipe still shows that Quint launched a server for P, not
# that it bound P or which process answered. It never kills a process.
#
# Every line printed starts `verify-quint:`; a failure prints one
# `verify-quint: FAILED:` line, detail lines, and exits 1. POSIX sh: no arrays,
# no `local`; lists are files under the temporary directory, read on their own
# descriptors, and `fail` is never called inside a command substitution or a
# pipeline, where it would exit only a subshell.
set -eu

LC_ALL=C
export LC_ALL
# Quint's gRPC client resolves localhost by getaddrinfo, as the port program
# does, unless this variable sends it to DNS servers, which could answer with
# an address the probe never saw. `just quint` already unsets the proxies.
unset GRPC_NODE_USE_ALTERNATIVE_RESOLVER

start=$(pwd -P)
project_root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)

say() {
    printf 'verify-quint: %s\n' "$*"
}

# report <message> [<detail>...]: the FAILED line and its details; no exit.
reported=''
report() {
    reported=yes
    printf 'verify-quint: FAILED: %s\n' "$1"
    shift
    for detail do
        printf 'verify-quint:   %s\n' "$detail"
    done
}

fail() {
    report "$@"
    exit 1
}

# show <file>: the file's last 40 lines, as detail lines.
show() {
    printf 'verify-quint:   the last 40 lines of its output:\n'
    tail -n 40 -- "$1" | sed 's/^/verify-quint: | /' || true
}

mode=''
part=''
receipts=''
dir=quint
case $# in
    0)
        mode=whole
        ;;
    1)
        case $1 in
            --*) fail "usage: verify-quint.sh [--whole [dir] | --part <part> <receipts> [dir] | --join <receipts> [dir]]" ;;
            *) mode=whole dir=$1 ;;
        esac
        ;;
    2)
        case $1 in
            --whole) mode=whole dir=$2 ;;
            --join) mode=join receipts=$2 ;;
            *) fail "usage: verify-quint.sh [--whole [dir] | --part <part> <receipts> [dir] | --join <receipts> [dir]]" ;;
        esac
        ;;
    3)
        case $1 in
            --join) mode=join receipts=$2 dir=$3 ;;
            --part) mode=part part=$2 receipts=$3 ;;
            *) fail "usage: verify-quint.sh [--whole [dir] | --part <part> <receipts> [dir] | --join <receipts> [dir]]" ;;
        esac
        ;;
    4)
        case $1 in
            --part) mode=part part=$2 receipts=$3 dir=$4 ;;
            *) fail "usage: verify-quint.sh [--whole [dir] | --part <part> <receipts> [dir] | --join <receipts> [dir]]" ;;
        esac
        ;;
    *)
        fail "usage: verify-quint.sh [--whole [dir] | --part <part> <receipts> [dir] | --join <receipts> [dir]]"
        ;;
esac

[ "$start" = "$project_root" ] ||
    fail "run from the repository root, $project_root, as the Justfile does, not $start"
command -v python >/dev/null 2>&1 ||
    fail "python is not on PATH; run the recipe as just verify-quint, in a worktree whose pixi environment is in place"

runner=scripts/verify-quint.sh
helper=scripts/verify-quint-model.py

# Git with no system, global or environment configuration, so that no setting
# of the developer's lets a drifted patch apply.
git_neutral() {
    env -u GIT_CONFIG_PARAMETERS -u GIT_CONFIG_COUNT -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE \
        GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
        git -c apply.whitespace=nowarn -c apply.ignoreWhitespace=no "$@"
}

# On exit: a stop with no FAILED line (a signal, or a command set -e ended)
# still prints one, any receipt published by this process is removed on failure
# (reporting if removal fails; a pre-existing receipt refused with `already
# holds` is never touched), the temporary directory goes, and a failure exits 1.
# A green run has removed the temporary directory already, before its last line.
published_receipt=''
publish_sig=''
on_exit() {
    ex=$1
    trap '' HUP INT TERM PIPE
    if [ -n "$publish_sig" ] && [ "$ex" -eq 0 ]; then
        ex=1
    fi
    if [ -n "$tmp" ] && ! rm -rf -- "${tmp:?}"; then
        if [ -z "$reported" ]; then
            printf 'verify-quint: FAILED: cannot remove the temporary directory %s\n' "$tmp" || true
            reported=yes
        else
            printf 'verify-quint:   also could not remove the temporary directory %s\n' "$tmp" || true
        fi
        ex=1
    fi
    if [ "$ex" -ne 0 ] && [ -n "$published_receipt" ]; then
        if ! rm -f -- "$published_receipt"; then
            if [ -z "$reported" ]; then
                printf 'verify-quint: FAILED: cannot remove published receipt %s after failure\n' "$published_receipt" || true
                reported=yes
            else
                printf 'verify-quint:   also could not remove published receipt %s\n' "$published_receipt" || true
            fi
        elif [ -e "$published_receipt" ] || [ -L "$published_receipt" ]; then
            if [ -z "$reported" ]; then
                printf 'verify-quint: FAILED: published receipt %s is still present after removal\n' "$published_receipt" || true
                reported=yes
            else
                printf 'verify-quint:   published receipt %s is still present after removal\n' "$published_receipt" || true
            fi
        fi
        published_receipt=''
    fi
    if [ "$ex" -ne 0 ] && [ -z "$reported" ]; then
        if [ -n "$publish_sig" ]; then
            printf 'verify-quint: FAILED: stopped by signal before finishing %s\n' "${part:-verify-quint}" || true
        else
            printf 'verify-quint: FAILED: stopped with status %s before saying why\n' "$ex" || true
        fi
        reported=yes
    fi
    [ "$ex" -eq 0 ] || ex=1
    exit "$ex"
}

tmp=''
trap 'on_exit "$?"' EXIT
trap 'exit 1' HUP INT TERM PIPE
tmp=$(mktemp -d "${TMPDIR:-/tmp}/verify-quint.XXXXXX") ||
    fail "cannot make a temporary directory under ${TMPDIR:-/tmp}"
if git_neutral -C "$tmp" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    fail "the temporary directory $tmp is inside a Git worktree, where git apply can skip a path in silence; set TMPDIR to a directory outside any worktree"
fi

# has_line <file> <line>: 0 if the file holds the line whole, 1 if not.
has_line() {
    if grep -Fxq -e "$2" -- "$1"; then
        return 0
    else
        hl_st=$?
    fi
    [ "$hl_st" -eq 1 ] || fail "grep could not read $1 (status $hl_st)"
    return 1
}

# has_match <grep option> <pattern> <file>: 0 if a line matches, 1 if not.
has_match() {
    if grep -q "$1" -e "$2" -- "$3"; then
        return 0
    else
        hm_st=$?
    fi
    [ "$hm_st" -eq 1 ] || fail "grep could not read $3 (status $hm_st)"
    return 1
}

# count <grep option> <pattern> <file>: sets n to the number of matching lines.
count() {
    if n=$(grep -c "$1" -e "$2" -- "$3"); then
        :
    else
        ct_st=$?
        [ "$ct_st" -eq 1 ] || fail "grep could not read $3 (status $ct_st)"
    fi
}

# lines <file>: sets n to the number of lines in the file.
lines() {
    n=$(wc -l <"$1") || fail "cannot read $1"
    n=$((n + 0))
}

# helper <args>: runs the model helper, which prints its own FAILED line.
helper() {
    if python -I -B "$helper" "$@"; then
        return 0
    else
        hp_st=$?
    fi
    [ "$hp_st" -eq 1 ] || fail "the model helper exited $hp_st"
    reported=yes
    exit 1
}

# quint_step <log> <message> <just quint arguments>: runs one offline `just
# quint` command, its output to <log>, and fails with <message> and the log.
quint_step() {
    qs_log=$1
    qs_message=$2
    shift 2
    if just quint "$@" </dev/null >"$qs_log" 2>&1; then
        return 0
    fi
    report "$qs_message"
    show "$qs_log"
    exit 1
}

# --- ports -----------------------------------------------------------------

# One program, three modes: `pick` prints a port the OS assigns on 127.0.0.1;
# `probe <P>` tests P once; `wait <P>` tests it every second. Each mode but
# `pick` has one monotonic deadline 10 s away, which bounds everything it does:
# resolving localhost runs on a thread the deadline abandons, each connection
# times out after 1 s or at the deadline, whichever is sooner, and no round
# starts after it. Each mode accepts free only from a round read in time. A
# round first resolves localhost and refuses, without connecting anywhere, any
# address that is not loopback. A connection is busy; ECONNREFUSED is free; for
# an IPv6 address only, EADDRNOTAVAIL, ENETUNREACH and EAFNOSUPPORT (no ::1) are
# free; a timeout or any other error is inconclusive. Exit 0 free, 1 busy, 2
# inconclusive; an error of the program itself exits 2, never 1.
port_program='
import errno, ipaddress, os, socket, sys, threading, time

FREE_V6 = {errno.EADDRNOTAVAIL, errno.ENETUNREACH, errno.EAFNOSUPPORT}
CODES = {"free": 0, "busy": 1, "unknown": 2}

def leave(code, lines):
    if lines:
        print("\n".join(lines))
    sys.stdout.flush()
    os._exit(code)

def label(family, sockaddr):
    if family == socket.AF_INET6 and sockaddr[3] and "%" not in sockaddr[0]:
        return sockaddr[0] + "%" + str(sockaddr[3])
    return sockaddr[0]

def loopback(address):
    try:
        return ipaddress.ip_address(address).is_loopback
    except ValueError:
        return False

def addresses(port):
    found = {
        (socket.AF_INET, ("127.0.0.1", port)),
        (socket.AF_INET6, ("::1", port, 0, 0)),
    }
    for family, _, _, _, sockaddr in socket.getaddrinfo("localhost", port, type=socket.SOCK_STREAM):
        if family in (socket.AF_INET, socket.AF_INET6):
            found.add((family, tuple(sockaddr)))
    return sorted(found, key=lambda item: (item[0], repr(item[1])))

def test(family, address, sockaddr, timeout):
    try:
        s = socket.socket(family, socket.SOCK_STREAM)
    except OSError as error:
        if family == socket.AF_INET6 and error.errno in FREE_V6:
            return "free", None
        return "unknown", address + ": cannot open a socket: " + str(error)
    s.settimeout(timeout)
    try:
        s.connect(sockaddr)
        return "busy", address + ": a connection succeeded"
    except TimeoutError:
        return "unknown", address + ": the connection timed out"
    except OSError as error:
        if error.errno == errno.ECONNREFUSED:
            return "free", None
        if family == socket.AF_INET6 and error.errno in FREE_V6:
            return "free", None
        return "unknown", address + ": " + str(error)
    finally:
        s.close()

def round_(port, deadline):
    try:
        targets = addresses(port)
    except OSError as error:
        return "unknown", ["localhost does not resolve: " + str(error)]
    off = [label(family, sockaddr) for family, sockaddr in targets if not loopback(sockaddr[0])]
    if off:
        return "unknown", ["localhost resolves to " + ", ".join(off) + ", not a loopback address; nothing was probed"]
    states, details = set(), []
    for family, sockaddr in targets:
        address = label(family, sockaddr)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            states.add("unknown")
            details.append(address + ": not probed, the 10 s deadline passed")
            continue
        state, detail = test(family, address, sockaddr, min(1, remaining))
        states.add(state)
        if detail:
            details.append(detail)
    state = "busy" if "busy" in states else "unknown" if "unknown" in states else "free"
    return state, details

def bounded(port, deadline):
    box = []
    def work():
        try:
            box.append(round_(port, deadline))
        except Exception as error:
            box.append(("unknown", ["the probe failed: " + type(error).__name__ + ": " + str(error)]))
    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(max(0, deadline - time.monotonic()))
    return box[0] if box else None

def main():
    mode = sys.argv[1]
    if mode == "pick":
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("127.0.0.1", 0))
            print(s.getsockname()[1])
        finally:
            s.close()
        leave(0, [])
    port = int(sys.argv[2])
    deadline = time.monotonic() + 10
    if mode == "probe":
        result = bounded(port, deadline)
        ended = time.monotonic()
        if result is None:
            leave(2, ["no probe ended within 10 s: localhost did not resolve in time"])
        if result[0] == "free" and ended > deadline:
            leave(2, ["the probe found it free, but was read after the 10 s deadline"])
        leave(CODES[result[0]], result[1])
    if mode != "wait":
        leave(2, ["unknown mode " + mode])
    last = None
    while True:
        result = bounded(port, deadline)
        ended = time.monotonic()
        if result is not None:
            last = result
            if result[0] == "free" and ended <= deadline:
                leave(0, [])
        if result is None or ended >= deadline:
            if last is None:
                leave(2, ["no round ended within 10 s: localhost did not resolve in time"])
            state, details = last
            if state == "free":
                leave(2, ["the last round found it free, but ended after the deadline"])
            leave(CODES[state], details)
        time.sleep(max(0, min(1, deadline - time.monotonic())))

try:
    main()
except Exception as error:
    leave(2, ["the port program failed: " + type(error).__name__ + ": " + str(error)])
'

# pick_port: sets port to a free port the OS assigns, never 8822.
pick_port() {
    if pp_out=$(python -I -B -c "$port_program" pick 2>&1); then
        :
    else
        pp_st=$?
        fail "could not pick a free port: python exited $pp_st" "$pp_out"
    fi
    case $pp_out in
        '' | *[!0-9]*) fail "could not pick a free port: python printed '$pp_out'" ;;
    esac
    [ "$pp_out" -ge 1024 ] && [ "$pp_out" -le 65535 ] ||
        fail "could not pick a free port: the OS assigned $pp_out, outside 1024 to 65535"
    [ "$pp_out" -ne 8822 ] ||
        fail "could not pick a free port: the OS assigned 8822, the port of runs by hand"
    port=$pp_out
}

# probe_port <P>: fails unless P is free on every loopback address.
probe_port() {
    if pr_out=$(python -I -B -c "$port_program" probe "$1" 2>&1); then
        return 0
    else
        pr_st=$?
    fi
    if [ "$pr_st" -eq 1 ]; then
        report "port $1, just assigned by the OS, is in use" "$pr_out"
        if command -v lsof >/dev/null 2>&1; then
            lsof -nP -iTCP:"$1" -sTCP:LISTEN >"$tmp/lsof.out" 2>&1 || true
            sed 's/^/verify-quint:   /' "$tmp/lsof.out" || true
        fi
        say "  another process took the port between the pick and the run; run the recipe again; this recipe never kills a process"
        exit 1
    fi
    fail "could not tell whether port $1 is free (status $pr_st)" "$pr_out"
}

# wait_free <P> <label> <log>: fails unless P is free within 10 s of a run.
wait_free() {
    if wf_out=$(python -I -B -c "$port_program" wait "$1" 2>&1); then
        return 0
    else
        wf_st=$?
    fi
    if [ "$wf_st" -eq 1 ]; then
        report "port $1 is still in use 10 s after $2" "$wf_out"
    else
        report "could not tell whether port $1 is free after $2 (status $wf_st)" "$wf_out"
    fi
    show "$3"
    exit 1
}

# --- runs ------------------------------------------------------------------

runs=0

# server_up <log> <label> <P>: fails if the log shows the Apalache server
# could not bind, failed while starting, or exited before the run ended.
server_up() {
    su_log=$1
    su_label=$2
    su_port=$3
    su_pat=''
    su_msg=''
    su_advice=''
    if has_match -E '^Error while starting Apalache server: Failed to bind to address' "$su_log"; then
        su_pat='^Error while starting Apalache server: Failed to bind to address'
        su_msg="did not start: the Apalache server Quint launched on localhost:$su_port could not bind"
        su_advice='run the recipe again'
    elif has_match -E '^Error while starting Apalache server:' "$su_log"; then
        su_pat='^Error while starting Apalache server:'
        su_msg="did not start: the Apalache server Quint launched on localhost:$su_port failed while starting"
    elif has_match -E '^Apalache server exited with code ([0-9][0-9]*|null), exiting as well$' "$su_log"; then
        su_pat='^Apalache server exited with code ([0-9][0-9]*|null), exiting as well$'
        su_msg="the Apalache server Quint launched on localhost:$su_port exited before the run ended"
    else
        return 0
    fi
    report "$su_label: $su_msg"
    if su_lines=$(grep -a -E -e "$su_pat" -- "$su_log"); then
        printf '%s\n' "$su_lines" | sed 's/^/verify-quint:   /' || true
    else
        su_st=$?
        printf 'verify-quint:   could not re-read %s (grep exited %s)\n' "$su_log" "$su_st"
    fi
    [ -z "$su_advice" ] || printf 'verify-quint:   %s\n' "$su_advice"
    show "$su_log"
    exit 1
}

# run_verify <label> <log> <file> <main> <n> <flags...>: one `verify` on its own
# port; sets st (its exit status), secs and port.
run_verify() {
    rv_label=$1
    rv_log=$2
    rv_file=$3
    rv_main=$4
    rv_n=$5
    shift 5
    pick_port
    probe_port "$port"
    rv_t0=$(date +%s) || fail "cannot read the clock"
    if FORCE_COLOR=0 just quint verify "$rv_file" --main="$rv_main" --init=init --step=step \
        --max-steps="$rv_n" --verbosity=4 --server-endpoint="localhost:$port" "$@" \
        </dev/null >"$rv_log" 2>&1; then
        st=0
    else
        st=$?
    fi
    rv_t1=$(date +%s) || rv_t1=''
    runs=$((runs + 1))
    server_up "$rv_log" "$rv_label" "$port"
    wait_free "$port" "$rv_label" "$rv_log"
    [ -n "$rv_t1" ] || fail "cannot read the clock"
    secs=$((rv_t1 - rv_t0))
    count -Fx 'No running Apalache server found, launching...' "$rv_log"
    rv_launching=$n
    count -Fx "Launching Apalache server on localhost:$port" "$rv_log"
    rv_launch=$n
    count -E '^Started Apalache server on pid=[0-9][0-9]*$' "$rv_log"
    rv_started=$n
    count -Fx "The Apalache server is running on port $port. Press Ctrl-C to stop." "$rv_log"
    rv_running=$n
    count -F 'Connecting with existing Apalache server' "$rv_log"
    rv_joined=$n
    rv_why=''
    if [ "$rv_launching" -ne 1 ]; then
        rv_why="'No running Apalache server found, launching...': $rv_launching lines, not 1"
    elif [ "$rv_launch" -ne 1 ]; then
        rv_why="'Launching Apalache server on localhost:$port': $rv_launch lines, not 1"
    elif [ "$rv_started" -ne 1 ]; then
        rv_why="'Started Apalache server on pid=<n>': $rv_started lines, not 1"
    elif [ "$rv_running" -ne 1 ]; then
        rv_why="'The Apalache server is running on port $port. Press Ctrl-C to stop.': $rv_running lines, not 1"
    elif [ "$rv_joined" -ne 0 ]; then
        rv_why="'Connecting with existing Apalache server': $rv_joined lines, not 0"
    fi
    if [ -n "$rv_why" ]; then
        report "$rv_label: did not start its own Apalache server on localhost:$port" "$rv_why"
        show "$rv_log"
        exit 1
    fi
}

mark=$(printf '\342\235\214')

# marks <log>: writes the names on the log's cross-mark lines to $tmp/marks.
# The old files go first, so a redirection that fails cannot leave the last
# log's marks to be read as this one's.
marks() {
    rm -f -- "$tmp/marks.lines" "$tmp/marks" || fail "cannot remove $tmp/marks.lines"
    if grep -e "^  $mark " -- "$1" >"$tmp/marks.lines"; then
        :
    else
        mk_st=$?
        [ "$mk_st" -eq 1 ] || fail "grep could not read $1 (status $mk_st)"
    fi
    sed "s/^  $mark //" "$tmp/marks.lines" >"$tmp/marks" || fail "cannot read $tmp/marks.lines"
}

# is_cex <log> <name>: 0 if the log is a counterexample to <name> alone.
is_cex() {
    has_match -E '^\[violation\] Found an issue \([0-9]+ms\)\.$' "$1" || return 1
    has_line "$1" 'error: found a counterexample' || return 1
    ! has_line "$1" 'error: reached a deadlock' || return 1
    marks "$1"
    lines "$tmp/marks"
    [ "$n" -eq 1 ] || return 1
    has_line "$tmp/marks" "$2"
}

# others <name>: sets others to the marked names other than <name>, space-separated.
others() {
    others=''
    while IFS= read -r other_name <&4; do
        [ "$other_name" = "$1" ] || others="$others${others:+ }$other_name"
    done 4<"$tmp/marks"
}

# checked <log> <label> <k>: fails unless Apalache checked k state invariants.
checked() {
    sed -n 's/^State 0: Checking \([0-9][0-9]*\) state invariants .*/\1/p' "$1" >"$tmp/checked" ||
        fail "cannot read $1"
    lines "$tmp/checked"
    if [ "$n" -eq 1 ] && has_line "$tmp/checked" "$3"; then
        return 0
    fi
    if [ "$n" -eq 0 ]; then
        ck_found=none
    else
        ck_found=''
        while IFS= read -r ck_k <&4; do
            ck_found="$ck_found${ck_found:+ and }$ck_k"
        done 4<"$tmp/checked"
    fi
    report "$2: Apalache checked $ck_found state invariants, not $3"
    show "$1"
    exit 1
}

# deadlock <log>: sets suffix to ': reached a deadlock' if the log says so.
deadlock() {
    suffix=''
    if has_line "$1" 'error: reached a deadlock'; then
        suffix=': reached a deadlock'
    fi
}

# shard_count <instance>: sets shards to its count of pass shards. Every instance has
# a row, so a row not found is a file not read, and fails. Never call it in a subshell.
shard_count() {
    shards=''
    while IFS= read -r sc_line <&5; do
        [ "${sc_line%% *}" != "$1" ] || shards=${sc_line#* }
    done 5<"$tmp/shards"
    [ -n "$shards" ] || fail "found no count of pass shards for $1 in $tmp/shards"
}

# bound_of <instance>: sets bound to its max-steps bound. Never call it in a subshell.
bound_of() {
    bound=''
    while IFS= read -r bo_line <&5; do
        [ "${bo_line%% *}" != "$1" ] || bound=${bo_line#* }
    done 5<"$tmp/bounds"
    [ -n "$bound" ] || fail "found no bound for $1 in $tmp/bounds"
}

# read_mutant_headers: checks NUL bytes and parses `# mutant:`, `# instance:`
# and `# property:` headers of every patch into $tmp/mutants.headers.
read_mutant_headers() {
    : >"$tmp/mutants.headers"
    mkdir -p "$tmp/m" || fail "cannot make $tmp/m"
    while IFS= read -r slug <&3; do
        patch=$dir/mutants/$slug.patch
        # A NUL byte fails first: `read` under dash drops it, so a header line
        # such as `# prop<NUL>erty:` would read as `# property:`.
        tr -d '\000' <"$patch" >"$tmp/m/$slug.nonul" || fail "cannot read $patch"
        if cmp -s "$tmp/m/$slug.nonul" "$patch"; then
            :
        else
            nu_st=$?
            [ "$nu_st" -eq 1 ] || fail "cmp could not compare $patch with its copy (status $nu_st)"
            fail "$patch holds a NUL byte, which no header line or hunk may hold"
        fi
        # The header: every line before the first `--- ` line.
        sed -n '/^--- /q; p' "$patch" >"$tmp/m/$slug.header" || fail "cannot read $patch"
        h_mutant=''
        h_instance=''
        h_property=''
        h_num=0
        while IFS= read -r hl <&4; do
            h_num=$((h_num + 1))
            case $hl in
                '# mutant: '?*) h_key=mutant h_value=${hl#'# mutant: '} ;;
                '# instance: '?*) h_key=instance h_value=${hl#'# instance: '} ;;
                '# property: '?*) h_key=property h_value=${hl#'# property: '} ;;
                '#'*)
                    h_kind=${hl#'#'}
                    h_kind=${h_kind# }
                    h_kind=${h_kind%%:*}
                    fail "$patch: header line $h_num is of a kind this recipe does not know, '$h_kind': '$hl'"
                    ;;
                *) fail "$patch: header line $h_num is not '# <kind>: <value>': '$hl'" ;;
            esac
            # A value of blanks alone names nothing. Under LC_ALL=C that is ASCII
            # white space; no other character is read as a blank.
            case $h_value in
                *[![:space:]]*) ;;
                *) fail "$patch: header line $h_num gives '# $h_key:' no value" ;;
            esac
            case $h_key in
                mutant) [ -z "$h_mutant" ] || fail "$patch: '# mutant:' is given twice"; h_mutant=$h_value ;;
                instance) [ -z "$h_instance" ] || fail "$patch: '# instance:' is given twice"; h_instance=$h_value ;;
                property) [ -z "$h_property" ] || fail "$patch: '# property:' is given twice"; h_property=$h_value ;;
            esac
        done 4<"$tmp/m/$slug.header"
        [ -n "$h_mutant" ] || fail "$patch has no '# mutant:' header line"
        [ -n "$h_instance" ] || fail "$patch has no '# instance:' header line"
        [ -n "$h_property" ] || fail "$patch has no '# property:' header line"
        has_line "$tmp/instances" "$h_instance" ||
            fail "$patch names the instance $h_instance, which the model does not have"
        [ "$h_property" != Canary ] || fail "$patch names Canary, which no mutant may name"
        has_line "$tmp/properties" "$h_property" ||
            fail "$patch names the property $h_property, which the recipe does not check"
        printf '%s %s %s\n' "$slug" "$h_instance" "$h_property" >>"$tmp/mutants.headers" ||
            fail "cannot write $tmp/mutants.headers"
    done 3<"$tmp/mutants.list"
}

# explicit_mutant_shard_count <instance>: sets m_shards to the explicit count
# in verify.txt (status 0), or leaves m_shards empty (status 1) if none was given.
explicit_mutant_shard_count() {
    m_shards=''
    while IFS= read -r ems_line <&5; do
        if [ "${ems_line%% *}" = "$1" ]; then
            m_shards=${ems_line#* }
            return 0
        fi
    done 5<"$tmp/mutant-shards.explicit"
    return 1
}

# mutant_shard_count <instance>: sets m_shards to the resolved shard count for
# an instance that has patches (status 0), or returns 1 if it has no patches.
mutant_shard_count() {
    m_shards=''
    while IFS= read -r msc_line <&5; do
        if [ "${msc_line%% *}" = "$1" ]; then
            m_shards=${msc_line#* }
            return 0
        fi
    done 5<"$tmp/mutant-shards"
    return 1
}

# prepare_mutant_shards: checks every explicit mutant-shards count against its
# instance's patch count before cutting (including instances with 0 patches),
# defaults to 1 only for instances with patches, cuts each instance's sorted
# slugs into shards by cost from costs.txt, and verifies each cut with
# `partition --slugs`.
prepare_mutant_shards() {
    : >"$tmp/mutant-shards"
    mkdir -p "$tmp/mutant-lists" "$tmp/mutant-cut" ||
        fail "cannot make $tmp/mutant-lists and $tmp/mutant-cut"
    while IFS= read -r pms_inst <&3; do
        : >"$tmp/mutant-lists/$pms_inst"
        pms_count=0
        while IFS= read -r pms_line <&4; do
            pms_slug=${pms_line%% *}
            pms_rest=${pms_line#* }
            if [ "${pms_rest%% *}" = "$pms_inst" ]; then
                printf '%s\n' "$pms_slug" >>"$tmp/mutant-lists/$pms_inst" ||
                    fail "cannot write $tmp/mutant-lists/$pms_inst"
                pms_count=$((pms_count + 1))
            fi
        done 4<"$tmp/mutants.headers"

        if explicit_mutant_shard_count "$pms_inst"; then
            if [ "${#m_shards}" -gt "${#pms_count}" ] || [ "$m_shards" -gt "$pms_count" ]; then
                fail "$m_shards is more shards than the $pms_count patches for $pms_inst (in $bounds)"
            fi
        else
            if has_match -E "^$pms_inst mutant-shards=" "$tmp/bounds.lines"; then
                fail "$bounds gives $pms_inst a count of mutant shards, which was not read"
            fi
            if [ "$pms_count" -eq 0 ]; then
                continue
            fi
            m_shards=1
        fi

        printf '%s %s\n' "$pms_inst" "$m_shards" >>"$tmp/mutant-shards" ||
            fail "cannot write $tmp/mutant-shards"
        mkdir "$tmp/mutant-cut/$pms_inst" || fail "cannot make $tmp/mutant-cut/$pms_inst"
        if python -I -B "$helper" cut --slugs --costs "$costs" --all-slugs "$tmp/mutants.list" "$tmp/mutant-lists/$pms_inst" "$m_shards" "$tmp/mutant-cut/$pms_inst"; then
            :
        else
            cu_st=$?
            [ "$cu_st" -eq 1 ] || fail "the model helper exited $cu_st"
            reported=yes
            say "  while cutting the mutants for $pms_inst; mutant shards: $m_shards, as $bounds says, or 1 if it does not"
            exit 1
        fi
        set --
        pms_k=1
        while [ "$pms_k" -le "$m_shards" ]; do
            set -- "$@" "$tmp/mutant-cut/$pms_inst/$pms_k"
            pms_k=$((pms_k + 1))
        done
        helper partition --slugs "$tmp/mutant-lists/$pms_inst" "$@"
    done 3<"$tmp/instances"
}

# mutant_header_of <slug>: sets h_property from $tmp/mutants.headers.
mutant_header_of() {
    h_property=''
    while IFS= read -r mho_line <&5; do
        if [ "${mho_line%% *}" = "$1" ]; then
            mho_rest=${mho_line#* }
            h_property=${mho_rest#* }
            return 0
        fi
    done 5<"$tmp/mutants.headers"
    fail "found no header for mutant $1 in $tmp/mutants.headers"
}

# mutant_expected_of <slug>: sets m_inst, prop and m_sha from $tmp/mutants.expected.
mutant_expected_of() {
    m_inst=''
    prop=''
    m_sha=''
    while IFS= read -r meo_line <&5; do
        if [ "${meo_line%% *}" = "$1" ]; then
            meo_rest=${meo_line#* }
            m_inst=${meo_rest%% *}
            meo_rest=${meo_rest#* }
            prop=${meo_rest%% *}
            m_sha=${meo_rest#* }
            return 0
        fi
    done 5<"$tmp/mutants.expected"
    fail "found no expectation for mutant $1 in $tmp/mutants.expected"
}

# hash_mutant_patches: hashes every patch listed in $tmp/mutants.list before
# read_mutant_headers reads any patch file.
hash_mutant_patches() {
    helper patch-digests "$dir/mutants" "$tmp/mutants.list" "$tmp/mutants.digests"
}

# check_mutants_list: lists $dir/mutants again with the helper's mutants
# subcommand and fails naming $dir/mutants if the patch list changed.
check_mutants_list() {
    helper mutants "$dir/mutants" "$tmp/mutants.list.recheck"
    if cmp -s "$tmp/mutants.list" "$tmp/mutants.list.recheck"; then
        return 0
    else
        cml_st=$?
        [ "$cml_st" -eq 1 ] ||
            fail "cmp could not compare $tmp/mutants.list with $tmp/mutants.list.recheck (status $cml_st)"
    fi
    fail "$dir/mutants changed while the recipe ran"
}

# recheck_inputs [slugs-file]: re-computes the five fixed digests and, when
# <slugs-file> is non-empty, the digests of those patches and (last) the
# listing of $dir/mutants; fails naming the changed file or directory.
recheck_inputs() {
    helper check-digests "$tmp/digests" model "$model" bounds "$bounds" costs "$costs" runner "$runner" helper "$helper"
    if [ -n "${1:-}" ]; then
        helper check-patch-digests "$dir/mutants" "$1" "$tmp/mutants.digests"
        check_mutants_list
    fi
}

# build_mutants_expected: joins $tmp/mutants.headers and $tmp/mutants.digests
# into `<slug> <inst> <prop> <sha256>` lines in $tmp/mutants.expected.
build_mutants_expected() {
    : >"$tmp/mutants.expected"
    while IFS= read -r mh_line <&3 && IFS= read -r md_line <&4; do
        mh_slug=${mh_line%% *}
        md_slug=${md_line%% *}
        [ "$mh_slug" = "$md_slug" ] ||
            fail "mutant digest list misaligned: $mh_slug vs $md_slug"
        printf '%s %s\n' "$mh_line" "${md_line#* }" >>"$tmp/mutants.expected" ||
            fail "cannot write $tmp/mutants.expected"
    done 3<"$tmp/mutants.headers" 4<"$tmp/mutants.digests"
    lines "$tmp/mutants.expected"
    [ "$n" -eq "$m" ] || fail "built $n mutant expectations for $m patches"
}

# check_mutant_patches <slugs-file>: runs the files, apply, cmp, typecheck,
# parse and same static checks on every patch listed in <slugs-file>.
check_mutant_patches() {
    cmp_slugs=$1
    cmp_checked=0
    printf 'quint/pachinko.qnt\n' >"$tmp/numstat.expected"
    while IFS= read -r slug <&3; do
        mutant_header_of "$slug"
        patch=$dir/mutants/$slug.patch
        patch_abs=$dir_abs/mutants/$slug.patch
        # The files: every file header outside a hunk names quint/pachinko.qnt.
        if awk '
            function count(spec) { return index(spec, ",") ? substr(spec, index(spec, ",") + 1) + 0 : 1 }
            old > 0 || new > 0 {
                c = substr($0, 1, 1)
                if (c == " " || $0 == "") { old--; new-- }
                else if (c == "-") { old-- }
                else if (c == "+") { new-- }
                else if (c != "\\") { print "is malformed: line " NR " ends a hunk early: " $0; exit 1 }
                next
            }
            /^--- / { if ($0 != "--- a/quint/pachinko.qnt") { print "names another file than quint/pachinko.qnt, on line " NR ": " $0; exit 1 }; next }
            /^\+\+\+ / { if ($0 != "+++ b/quint/pachinko.qnt") { print "names another file than quint/pachinko.qnt, on line " NR ": " $0; exit 1 }; next }
            /^@@ / {
                split($0, f, " ")
                old = count(substr(f[2], 2)); new = count(substr(f[3], 2))
                next
            }
        ' "$patch" >"$tmp/m/$slug.files" 2>&1; then
            :
        else
            why=''
            while IFS= read -r why_line <&4 || [ -n "$why_line" ]; do
                why="$why${why:+; }$why_line"
            done 4<"$tmp/m/$slug.files"
            fail "$patch ${why:-is malformed: awk could not read it}"
        fi
        mkdir -p "$tmp/m/$slug/quint"
        copy=$tmp/m/$slug/quint/pachinko.qnt
        cp -- "$model" "$copy" || fail "cannot copy $model"
        if git_neutral -C "$tmp/m/$slug" apply --numstat "$patch_abs" >"$tmp/m/$slug.numstat" 2>&1; then
            :
        else
            report "$patch does not apply" "re-cut it against the current model, keeping its mutation and its property (shared rule 11)"
            sed 's/^/verify-quint:   /' "$tmp/m/$slug.numstat" || true
            exit 1
        fi
        cut -f 3 "$tmp/m/$slug.numstat" >"$tmp/m/$slug.paths" || fail "cannot read $tmp/m/$slug.numstat"
        if cmp -s "$tmp/m/$slug.paths" "$tmp/numstat.expected"; then
            :
        else
            paths=''
            while IFS= read -r path_line <&4 || [ -n "$path_line" ]; do
                paths="$paths${paths:+ }$path_line"
            done 4<"$tmp/m/$slug.paths"
            fail "$patch touches other than quint/pachinko.qnt alone, by git apply --numstat: ${paths:-no file}"
        fi
        if git_neutral -C "$tmp/m/$slug" apply "$patch_abs" >"$tmp/m/$slug.apply" 2>&1; then
            :
        else
            report "$patch does not apply" "re-cut it against the current model, keeping its mutation and its property (shared rule 11)"
            sed 's/^/verify-quint:   /' "$tmp/m/$slug.apply" || true
            exit 1
        fi
        if cmp -s "$model" "$copy"; then
            fail "$patch changes nothing"
        else
            cp_st=$?
            [ "$cp_st" -eq 1 ] || fail "cmp could not compare $model with its patched copy (status $cp_st)"
        fi
        quint_step "$tmp/m/$slug.typecheck" "$slug does not typecheck: an error, not a catch" typecheck "$copy"
        quint_step "$tmp/m/$slug.parse" "$slug: the patched model does not parse" parse "$copy" --out="$tmp/m/$slug.json"
        if python -I -B "$helper" same "$tmp/model.json" "$tmp/m/$slug.json" "$h_property"; then
            :
        else
            sm_st=$?
            [ "$sm_st" -eq 1 ] || fail "the model helper exited $sm_st"
            reported=yes
            say "  in $patch"
            exit 1
        fi
        cmp_checked=$((cmp_checked + 1))
    done 3<"$cmp_slugs"
    lines "$cmp_slugs"
    [ "$cmp_checked" -eq "$n" ] || fail "checked $cmp_checked patches, not the $n in $cmp_slugs"
}

# print_instance_roster <instance> <bound>: prints the instance's property line.
print_instance_roster() {
    pir_names=''
    while IFS= read -r pir_prop <&5; do
        pir_names="$pir_names${pir_names:+ }$pir_prop"
    done 5<"$tmp/properties"
    say "$1: max-steps $2; properties: $pir_names"
}

# print_shard_roster <instance> <k> <shards>: prints shard k's property line.
print_shard_roster() {
    psr_names=''
    while IFS= read -r psr_prop <&5; do
        psr_names="$psr_names${psr_names:+ }$psr_prop"
    done 5<"$tmp/cut/$1/$2"
    say "$1: pass $2 of $3: properties: $psr_names"
}

# run_canary <instance> <bound>: runs the whole canary and appends its receipt line.
run_canary() {
    rc_inst=$1
    rc_bound=$2
    set --
    while IFS= read -r rc_prop <&4; do
        set -- "$@" "$rc_prop"
    done 4<"$tmp/properties"
    [ "$#" -eq "$p" ] || fail "$rc_inst: built $# property arguments for $p properties"
    rc_log=$tmp/$rc_inst.canary.log
    run_verify "$rc_inst" "$rc_log" "$model" "$rc_inst" "$rc_bound" --invariants "$@" Canary
    marks "$rc_log"
    others Canary
    if [ -n "$others" ]; then
        report "$rc_inst: violated on the unchanged model: $others"
        sed "s/^/verify-quint:   $mark /" "$tmp/marks" || true
        show "$rc_log"
        exit 1
    fi
    if [ "$st" -eq 1 ] && is_cex "$rc_log" Canary; then
        checked "$rc_log" "$rc_inst" "$((p + 1))"
        say "$rc_inst: Canary violated ($secs s, port $port)"
    elif [ "$st" -eq 0 ] && has_match -E '^\[ok\] No violation found \([0-9]+ms\)\.$' "$rc_log"; then
        report "$rc_inst: Canary was not violated"
        show "$rc_log"
        exit 1
    else
        deadlock "$rc_log"
        report "$rc_inst: the canary run is not a counterexample to Canary$suffix" "exit $st"
        show "$rc_log"
        exit 1
    fi
    printf 'canary %s %s %s\n' "$rc_inst" "$rc_bound" "$((p + 1))" >>"$tmp/receipt.body" ||
        fail "cannot write $tmp/receipt.body"
}

# run_pass_shard <instance> <bound> <k> <shards>: runs pass shard k, records the
# names it carried into $tmp/ran/<inst>/<k> and appends its receipt line; sets s.
run_pass_shard() {
    rp_inst=$1
    rp_bound=$2
    rp_k=$3
    rp_shards=$4
    rp_label="$rp_inst: pass $rp_k of $rp_shards"
    rp_shard=$tmp/cut/$rp_inst/$rp_k
    lines "$rp_shard"
    s=$n
    set --
    while IFS= read -r rp_prop <&4; do
        set -- "$@" "$rp_prop"
    done 4<"$rp_shard"
    [ "$s" -gt 0 ] && [ "$#" -eq "$s" ] || fail "$rp_label: built $# property arguments for $s properties"
    rp_log=$tmp/$rp_inst.pass.$rp_k.log
    run_verify "$rp_label" "$rp_log" "$model" "$rp_inst" "$rp_bound" --invariants "$@"
    marks "$rp_log"
    others ''
    if [ -n "$others" ]; then
        report "$rp_label: violated on the unchanged model: $others"
        sed "s/^/verify-quint:   $mark /" "$tmp/marks" || true
        show "$rp_log"
        exit 1
    fi
    if [ "$st" -eq 0 ] && has_match -E '^\[ok\] No violation found \([0-9]+ms\)\.$' "$rp_log"; then
        checked "$rp_log" "$rp_label" "$s"
        say "$rp_label: $s properties hold for $rp_bound steps ($secs s, port $port)"
    else
        deadlock "$rp_log"
        if [ -n "$suffix" ]; then
            report "$rp_label: the pass reached a deadlock" "exit $st"
        else
            report "$rp_label: the pass is not '[ok] No violation found'" "exit $st"
        fi
        show "$rp_log"
        exit 1
    fi
    mkdir -p "$tmp/ran/$rp_inst" || fail "cannot make $tmp/ran/$rp_inst"
    printf '%s\n' "$@" >"$tmp/ran/$rp_inst/$rp_k" || fail "cannot write $tmp/ran/$rp_inst/$rp_k"
    rp_names=''
    for rp_arg do
        rp_names="$rp_names${rp_names:+ }$rp_arg"
    done
    printf 'pass %s %s %s\n' "$rp_inst" "$rp_bound" "$rp_names" >>"$tmp/receipt.body" ||
        fail "cannot write $tmp/receipt.body"
}

# run_witnesses <instance> <bound>: runs every witness of <instance> and appends
# each receipt line.
run_witnesses() {
    rw_inst=$1
    rw_bound=$2
    while IFS= read -r witness <&4; do
        rw_log=$tmp/$rw_inst.$witness.log
        run_verify "$rw_inst" "$rw_log" "$model" "$rw_inst" "$rw_bound" --no-invariant --observation="$witness"
        if [ "$st" -eq 0 ] && has_match -E "^\\[observed\\] Observed $witness, which stopped the run \\([0-9]+ms\\)\\.\$" "$rw_log"; then
            say "$rw_inst: $witness reached ($secs s, port $port)"
        elif [ "$st" -eq 1 ] && has_match -E '^\[not observed\] ' "$rw_log"; then
            report "$rw_inst: $witness was not reached within $rw_bound steps"
            show "$rw_log"
            exit 1
        else
            deadlock "$rw_log"
            report "$rw_inst: the run of $witness is not an observation$suffix" "exit $st"
            show "$rw_log"
            exit 1
        fi
        printf 'witness %s %s %s\n' "$rw_inst" "$rw_bound" "$witness" >>"$tmp/receipt.body" ||
            fail "cannot write $tmp/receipt.body"
    done 4<"$tmp/witnesses"
}

# run_mutants_shard <instance> <bound> <k>: runs every patch in shard <k> of
# <instance> in shard order and appends each receipt line.
run_mutants_shard() {
    rm_inst=$1
    rm_bound=$2
    rm_k=$3
    rm_shard=$tmp/mutant-cut/$rm_inst/$rm_k
    while IFS= read -r slug <&6; do
        mutant_expected_of "$slug"
        [ "$m_inst" = "$rm_inst" ] ||
            fail "mutant $slug in shard $rm_k of $rm_inst names $m_inst"
        rm_log=$tmp/m/$slug.verify.log
        run_verify "$slug" "$rm_log" "$tmp/m/$slug/quint/pachinko.qnt" "$rm_inst" "$rm_bound" --invariants "$prop"
        if [ "$st" -eq 1 ] && is_cex "$rm_log" "$prop"; then
            say "$slug: caught by $prop ($secs s, port $port)"
        elif [ "$st" -eq 0 ] && has_match -E '^\[ok\] No violation found \([0-9]+ms\)\.$' "$rm_log"; then
            report "$slug: survives: $prop held for $rm_bound steps" "if another property catches it, the patch names the wrong one"
            show "$rm_log"
            exit 1
        else
            deadlock "$rm_log"
            report "$slug: not a counterexample to $prop$suffix" "exit $st"
            show "$rm_log"
            exit 1
        fi
        printf 'mutant %s %s %s %s %s\n' "$slug" "$rm_inst" "$rm_bound" "$prop" "$m_sha" >>"$tmp/receipt.body" ||
            fail "cannot write $tmp/receipt.body"
    done 6<"$rm_shard"
}

# finish_join <receipts-dir>: runs the join check, prints the closing lines,
# removes $tmp, and prints the final green line.
finish_join() {
    fj_receipts=$1
    helper join --costs "$costs" "$fj_receipts" "$dir" "$tmp/digests" "$tmp/bounds" "$tmp/shards" \
        "$tmp/cut" "$tmp/mutant-shards" "$tmp/mutant-cut" "$tmp/properties" \
        "$tmp/witnesses" "$tmp/mutants.expected" "$tmp/join.out"
    join_runs=''
    join_receipts=''
    join_secs=''
    while IFS= read -r fj_line <&3; do
        case ${fj_line%% *} in
            runs) join_runs=${fj_line#* } ;;
            receipts) join_receipts=${fj_line#* } ;;
            seconds) join_secs=${fj_line#* } ;;
        esac
    done 3<"$tmp/join.out"
    [ -n "$join_runs" ] && [ -n "$join_receipts" ] && [ -n "$join_secs" ] ||
        fail "join output in $tmp/join.out is incomplete"
    recheck_inputs "$tmp/mutants.list"

    while IFS= read -r line <&3; do
        inst=${line%% *}
        shard_count "$inst"
        if [ "$shards" -eq 1 ]; then
            runs_word=run
        else
            runs_word=runs
        fi
        say "$inst: $p properties hold for ${line#* } steps, in $shards pass $runs_word"
    done 3<"$tmp/bounds"
    untested=''
    while IFS= read -r prop <&3; do
        tested=no
        while IFS= read -r line <&4; do
            rest=${line#* }
            rest=${rest#* }
            [ "${rest%% *}" != "$prop" ] || tested=yes
        done 4<"$tmp/mutants.expected"
        [ "$tested" = yes ] || untested="$untested${untested:+ }$prop"
    done 3<"$tmp/properties"
    say "not mutation-tested: ${untested:-none}"
    if [ "$join_receipts" -eq 1 ]; then
        receipts_word=receipt
    else
        receipts_word=receipts
    fi
    # The temporary directory goes before the last line, so a green last line is
    # never followed by a failure.
    gone=$tmp
    tmp=''
    rm -rf -- "${gone:?}" || fail "cannot remove the temporary directory $gone"
    say "$dir: verified in $join_secs s: $counts, $join_runs runs, $join_receipts $receipts_word"
}

# --- static checks ------------------------------------------------------------

t_start=$(date +%s) || fail "cannot read the clock"
# The directory itself, never a link to it, so a run on quint reads quint. The
# trailing slashes go first, since `[ -L quint/ ]` follows the link.
dir_link=${dir%"${dir##*[!/]}"}
[ -z "$dir_link" ] || [ ! -L "$dir_link" ] ||
    fail "$dir is a symbolic link: give the directory itself, not a link to it"
[ -d "$dir" ] || fail "$dir is not a directory"
dir_abs=$(CDPATH='' cd -- "$dir" && pwd -P) || fail "cannot resolve $dir"
model=$dir/pachinko.qnt
[ -e "$model" ] || [ -L "$model" ] || fail "$model: pachinko.qnt is missing"
# Every entry of the directory, hidden ones too: pachinko.qnt and no other .qnt.
helper files "$dir"
bounds=$dir/verify.txt
# The file itself, as the directory and the model are: a link could give the
# bounds of a file outside the directory.
[ ! -L "$bounds" ] || fail "$bounds is a symbolic link: the bounds are a file of $dir itself"
[ -f "$bounds" ] || fail "$bounds is missing"
costs=$dir/costs.txt
[ ! -L "$costs" ] || fail "$costs is a symbolic link: the costs table is a file of $dir itself"
[ -f "$costs" ] || fail "$costs is missing"
# Compute the five fixed digests before reading the model, bounds or costs
# table, so a lasting edit made between the first read and the recheck before
# write-receipt or the join verdict fails that recheck.
helper digests "$tmp/digests" model "$model" bounds "$bounds" costs "$costs" runner "$runner" helper "$helper"

quint_step "$tmp/parse.log" "$model does not parse" parse "$model" --out="$tmp/model.json"
helper lists "$tmp/model.json" "$tmp/lists"
sed -n 's/^instance //p' "$tmp/lists" >"$tmp/instances" || fail "cannot read $tmp/lists"
sed -n 's/^witness //p' "$tmp/lists" >"$tmp/witnesses" || fail "cannot read $tmp/lists"
sed -n 's/^property //p' "$tmp/lists" >"$tmp/properties" || fail "cannot read $tmp/lists"
lines "$tmp/instances"
i=$n
lines "$tmp/witnesses"
w=$n
lines "$tmp/properties"
p=$n

# verify.txt: `#` lines and blank lines dropped, each other line by its number.
# A last line with no newline is read like any other. A NUL byte fails first,
# since `read` drops it, and a row could vanish or lose its tail.
tr -d '\000' <"$bounds" >"$tmp/bounds.nonul" || fail "cannot read $bounds"
if cmp -s "$tmp/bounds.nonul" "$bounds"; then
    :
else
    nu_st=$?
    [ "$nu_st" -eq 1 ] || fail "cmp could not compare $bounds with its copy (status $nu_st)"
    fail "$bounds holds a NUL byte, which no row may hold"
fi
sed -n '/^#/d; /^[[:space:]]*$/d; =; p' "$bounds" >"$tmp/bounds.lines" || fail "cannot read $bounds"
: >"$tmp/bounds"
: >"$tmp/bound.names"
: >"$tmp/shards"
: >"$tmp/shard.names"
: >"$tmp/mutant-shards.explicit"
: >"$tmp/mutant-shard.names"
while IFS= read -r num <&3 && { IFS= read -r line <&3 || [ -n "$line" ]; }; do
    case $line in
        *' '*) ;;
        *) fail "$bounds line $num is not '<module> max-steps=<n>', '<module> pass-shards=<n>' or '<module> mutant-shards=<n>': '$line'" ;;
    esac
    name=${line%% *}
    rest=${line#* }
    case $rest in
        *=*) ;;
        *) fail "$bounds line $num is not '<module> max-steps=<n>', '<module> pass-shards=<n>' or '<module> mutant-shards=<n>': '$line'" ;;
    esac
    key=${rest%%=*}
    value=${rest#*=}
    case $key in
        max-steps | pass-shards | mutant-shards) ;;
        *[!a-z-]* | '') fail "$bounds line $num is not '<module> max-steps=<n>', '<module> pass-shards=<n>' or '<module> mutant-shards=<n>': '$line'" ;;
        *) fail "$bounds line $num is of a kind this recipe does not know, '$key': '$line'" ;;
    esac
    case $name in
        '' | [!A-Za-z_]* | *[!A-Za-z0-9_]*) fail "$bounds line $num is not '<module> max-steps=<n>', '<module> pass-shards=<n>' or '<module> mutant-shards=<n>': '$line'" ;;
    esac
    case $key=$value in
        max-steps=0) fail "$bounds line $num gives $name a bound of 0: '$line'" ;;
        pass-shards=0) fail "$bounds line $num gives $name a count of 0 pass shards: '$line'" ;;
        mutant-shards=0) fail "$bounds line $num gives $name a count of 0 mutant shards: '$line'" ;;
    esac
    case $value in
        '' | 0* | *[!0-9]*) fail "$bounds line $num is not '<module> max-steps=<n>', '<module> pass-shards=<n>' or '<module> mutant-shards=<n>': '$line'" ;;
    esac
    case $key in
        max-steps) row=bound rows=$tmp/bounds what='bound' ;;
        pass-shards) row=shard rows=$tmp/shards what='count of pass shards' ;;
        mutant-shards) row=mutant-shard rows=$tmp/mutant-shards.explicit what='count of mutant shards' ;;
    esac
    if has_line "$tmp/$row.names" "$name"; then
        fail "$bounds line $num gives $name a second $what: '$line'"
    fi
    has_line "$tmp/instances" "$name" ||
        fail "$bounds line $num names $name, which the model does not have"
    printf '%s\n' "$name" >>"$tmp/$row.names"
    printf '%s %s\n' "$name" "$value" >>"$rows"
done 3<"$tmp/bounds.lines"
while IFS= read -r inst <&3; do
    has_line "$tmp/bound.names" "$inst" || fail "$inst is not in $bounds"
    # No pass-shards line means one shard, written down as a row like any other.
    # grep looks for the line again, so one the loop above lost is not read as none.
    if ! has_line "$tmp/shard.names" "$inst"; then
        if has_match -E "^$inst pass-shards=" "$tmp/bounds.lines"; then
            fail "$bounds gives $inst a count of pass shards, which was not read"
        fi
        printf '%s 1\n' "$inst" >>"$tmp/shards"
    fi
done 3<"$tmp/instances"

# The pass shards: the helper cuts the property list for each instance by
# measured cost (decision 0031), and its guard reads back the files the pass
# runs then read.
pass_runs=0
mkdir "$tmp/cut" "$tmp/ran" || fail "cannot make $tmp/cut and $tmp/ran"
while IFS= read -r inst <&3; do
    shard_count "$inst"
    mkdir "$tmp/cut/$inst" || fail "cannot make $tmp/cut/$inst"
    if python -I -B "$helper" cut --costs "$costs" "$tmp/properties" "$shards" "$tmp/cut/$inst"; then
        :
    else
        cu_st=$?
        [ "$cu_st" -eq 1 ] || fail "the model helper exited $cu_st"
        reported=yes
        say "  while cutting the model's properties for $inst; pass shards: $shards, as $bounds says, or 1 if it does not"
        exit 1
    fi
    set --
    k=1
    while [ "$k" -le "$shards" ]; do
        set -- "$@" "$tmp/cut/$inst/$k"
        k=$((k + 1))
    done
    helper partition "$tmp/properties" "$@"
    pass_runs=$((pass_runs + shards))
done 3<"$tmp/instances"

# The mutants directory listing (reads no patch file content yet).
helper mutants "$dir/mutants" "$tmp/mutants.list"
lines "$tmp/mutants.list"
m=$n

# Coarse guard without reading patch files: no instance can have more mutant
# shards than the whole directory holds patches. Per-instance counts (including
# 0-patch instances) are checked before cutting in prepare_mutant_shards.
while IFS= read -r ms_line <&3; do
    ms_inst=${ms_line%% *}
    ms_val=${ms_line#* }
    if [ "${#ms_val}" -gt "${#m}" ] || [ "$ms_val" -gt "$m" ]; then
        fail "$ms_val is more shards than the $m patches in $dir/mutants (for $ms_inst in $bounds)"
    fi
done 3<"$tmp/mutant-shards.explicit"

if [ "$i" -eq 1 ]; then
    instances_word=instance
else
    instances_word=instances
fi
counts="$i $instances_word, $p properties, $w witnesses, $m mutants"

# --- mode dispatch ------------------------------------------------------------

if [ "$mode" = join ]; then
    hash_mutant_patches
    read_mutant_headers
    prepare_mutant_shards
    build_mutants_expected
    say "$dir: $counts"
    while IFS= read -r line <&3; do
        inst=${line%% *}
        bound=${line#* }
        print_instance_roster "$inst" "$bound"
        shard_count "$inst"
        k=1
        while [ "$k" -le "$shards" ]; do
            print_shard_roster "$inst" "$k" "$shards"
            k=$((k + 1))
        done
    done 3<"$tmp/bounds"
    finish_join "$receipts"
    exit 0
fi

if [ "$mode" = part ]; then
    part_kind=''
    part_inst=''
    part_k=''
    part_n=''
    case $part in
        *.witnesses)
            part_inst=${part%.witnesses}
            if has_line "$tmp/instances" "$part_inst"; then
                part_kind=witnesses
            fi
            ;;
        *.pass-*of*)
            part_inst=${part%%.pass-*}
            part_rest=${part#"$part_inst".pass-}
            part_k=${part_rest%%of*}
            part_n=${part_rest#*of}
            if [ "$part" = "$part_inst.pass-${part_k}of${part_n}" ] && has_line "$tmp/instances" "$part_inst"; then
                part_nums=yes
                case $part_k in '' | 0* | *[!0-9]*) part_nums=no ;; esac
                case $part_n in '' | 0* | *[!0-9]*) part_nums=no ;; esac
                if [ "$part_nums" = yes ]; then
                    shard_count "$part_inst"
                    if [ "${#part_k}" -le "${#shards}" ] && [ "${#part_n}" -le "${#shards}" ] &&
                        [ "$part_n" -eq "$shards" ] && [ "$part_k" -ge 1 ] && [ "$part_k" -le "$shards" ]; then
                        part_kind=pass
                    fi
                fi
            fi
            ;;
        *.mutants-*of*)
            part_inst=${part%%.mutants-*}
            part_rest=${part#"$part_inst".mutants-}
            part_k=${part_rest%%of*}
            part_n=${part_rest#*of}
            if [ "$part" = "$part_inst.mutants-${part_k}of${part_n}" ] && has_line "$tmp/instances" "$part_inst"; then
                part_nums=yes
                case $part_k in '' | 0* | *[!0-9]*) part_nums=no ;; esac
                case $part_n in '' | 0* | *[!0-9]*) part_nums=no ;; esac
                if [ "$part_nums" = yes ]; then
                    part_kind=mutants
                fi
            fi
            ;;
    esac
    [ -n "$part_kind" ] || fail "$part is not a part of $dir"

    if [ "$part_kind" = mutants ]; then
        hash_mutant_patches
        read_mutant_headers
        prepare_mutant_shards
        if ! mutant_shard_count "$part_inst" ||
            [ "${#part_k}" -gt "${#m_shards}" ] || [ "${#part_n}" -gt "${#m_shards}" ] ||
            [ "$part_n" -ne "$m_shards" ] || [ "$part_k" -lt 1 ] || [ "$part_k" -gt "$m_shards" ]; then
            fail "$part is not a part of $dir"
        fi
    fi

    [ -n "$receipts" ] || fail "no receipts directory given"
    receipts_link=${receipts%"${receipts##*[!/]}"}
    [ -z "$receipts_link" ] || [ ! -L "$receipts_link" ] ||
        fail "$receipts is a symbolic link: give the receipts directory itself, not a link to it"
    [ -d "$receipts" ] || fail "$receipts is not a directory"

    if [ -z "$receipts_link" ]; then
        receipt_out=/$part.receipt
    else
        receipt_out=$receipts_link/$part.receipt
    fi
    [ ! -e "$receipt_out" ] && [ ! -L "$receipt_out" ] ||
        fail "$receipts already holds $part.receipt"

    if [ "$part_kind" = mutants ]; then
        check_mutant_patches "$tmp/mutant-cut/$part_inst/$part_k"
        build_mutants_expected
    fi

    bound_of "$part_inst"
    say "$dir: $counts"
    print_instance_roster "$part_inst" "$bound"
    : >"$tmp/receipt.body"
    printf 'part %s\n' "$part" >>"$tmp/receipt.body" || fail "cannot write $tmp/receipt.body"

    case $part_kind in
        pass)
            print_shard_roster "$part_inst" "$part_k" "$part_n"
            run_canary "$part_inst" "$bound"
            run_pass_shard "$part_inst" "$bound" "$part_k" "$part_n"
            expected_part_runs=2
            ;;
        witnesses)
            run_witnesses "$part_inst" "$bound"
            expected_part_runs=$w
            ;;
        mutants)
            run_mutants_shard "$part_inst" "$bound" "$part_k"
            lines "$tmp/mutant-cut/$part_inst/$part_k"
            expected_part_runs=$n
            ;;
    esac

    [ "$runs" -eq "$expected_part_runs" ] ||
        fail "$part: made $runs runs, not the $expected_part_runs that this part needs"
    t_end=$(date +%s) || fail "cannot read the clock"
    part_secs=$((t_end - t_start))
    if [ "$part_kind" = mutants ]; then
        recheck_inputs "$tmp/mutant-cut/$part_inst/$part_k"
    else
        recheck_inputs ''
    fi
    publish_sig=''
    trap 'publish_sig=yes' HUP INT TERM PIPE
    [ -z "$publish_sig" ] || fail "stopped by signal before writing $part.receipt"
    helper write-receipt "$receipt_out" "$tmp/digests" "$tmp/receipt.body" "$part_secs"
    published_receipt=$receipt_out
    [ -z "$publish_sig" ] || fail "stopped by signal before finishing $part"
    gone=$tmp
    tmp=''
    rm -rf -- "${gone:?}" || fail "cannot remove the temporary directory $gone"
    [ -z "$publish_sig" ] || fail "stopped by signal before finishing $part"
    say "$dir: part $part done in $part_secs s: $runs runs; a receipt, not a verdict"
    [ -z "$publish_sig" ] || fail "stopped by signal before finishing $part"
    exit 0
fi

# --- whole mode ---------------------------------------------------------------

hash_mutant_patches
read_mutant_headers
prepare_mutant_shards
check_mutant_patches "$tmp/mutants.list"
build_mutants_expected

say "$dir: $counts"
: >"$tmp/receipt.body"

# Each instance: canary, pass shards, witnesses.
while IFS= read -r line <&3; do
    inst=${line%% *}
    bound=${line#* }
    print_instance_roster "$inst" "$bound"
    shard_count "$inst"
    k=1
    while [ "$k" -le "$shards" ]; do
        print_shard_roster "$inst" "$k" "$shards"
        k=$((k + 1))
    done

    passed=0
    k=1
    while [ "$k" -le "$shards" ]; do
        printf 'part %s.pass-%sof%s\n' "$inst" "$k" "$shards" >>"$tmp/receipt.body" ||
            fail "cannot write $tmp/receipt.body"
        if [ "$k" -eq 1 ]; then
            run_canary "$inst" "$bound"
        fi
        run_pass_shard "$inst" "$bound" "$k" "$shards"
        passed=$((passed + s))
        k=$((k + 1))
    done
    [ "$passed" -eq "$p" ] || fail "$inst: its $shards pass shards named $passed properties, not $p"
    # The names the runs carried, not the files the cut wrote.
    set --
    k=1
    while [ "$k" -le "$shards" ]; do
        set -- "$@" "$tmp/ran/$inst/$k"
        k=$((k + 1))
    done
    helper partition "$tmp/properties" "$@"

    printf 'part %s.witnesses\n' "$inst" >>"$tmp/receipt.body" ||
        fail "cannot write $tmp/receipt.body"
    run_witnesses "$inst" "$bound"
done 3<"$tmp/bounds"

# Each instance that has patches: its mutants parts, shard by shard.
while IFS= read -r line <&3; do
    inst=${line%% *}
    bound=${line#* }
    if ! mutant_shard_count "$inst"; then
        continue
    fi
    k=1
    while [ "$k" -le "$m_shards" ]; do
        printf 'part %s.mutants-%sof%s\n' "$inst" "$k" "$m_shards" >>"$tmp/receipt.body" ||
            fail "cannot write $tmp/receipt.body"
        run_mutants_shard "$inst" "$bound" "$k"
        k=$((k + 1))
    done
done 3<"$tmp/bounds"

expected=$((i * (1 + w) + pass_runs + m))
[ "$runs" -eq "$expected" ] || fail "made $runs runs, not the $expected that $counts and $pass_runs pass shards need"
t_end=$(date +%s) || fail "cannot read the clock"
whole_secs=$((t_end - t_start))
recheck_inputs "$tmp/mutants.list"
mkdir "$tmp/receipts" || fail "cannot make $tmp/receipts"
helper write-receipt "$tmp/receipts/whole.receipt" "$tmp/digests" "$tmp/receipt.body" "$whole_secs"
finish_join "$tmp/receipts"
