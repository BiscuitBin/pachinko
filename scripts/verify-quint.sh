#!/bin/sh
# just verify-quint [dir]: verify the Quint model in <dir> (default quint/),
# which holds pachinko.qnt, verify.txt and mutants/ (decision 0022). Not a
# gate in `just check`: CI's quint job runs it. It needs `just install-quint`,
# `just install-apalache` and `just install-quint-evaluator`, and runs offline.
#
# The runs (point 7). Static checks first, so a broken list or patch fails in
# seconds: scripts/verify-quint-model.py reads the parsed model and lists its
# instances, rules, witnesses and properties; quint/verify.txt gives each
# instance its bound and its count of pass shards; the properties are cut into
# that many shards; each mutant's header, files, apply, cmp, typecheck and the
# property it names are checked. Then, for each instance at its bound: the
# canary run (every property and Canary, which must be the one violated), the
# pass (one run per shard, its properties, `[ok]`) and one run per witness
# (`[observed]`). Then each mutant on its patched copy. Every run is
#   FORCE_COLOR=0 just quint verify <file> --main=<instance> --init=init
#     --step=step --max-steps=<n> --verbosity=4
#     --server-endpoint=localhost:<P> <property flags>
# with the model first, since --invariants takes every word after it.
#
# The pass shards (QM15). `<module> pass-shards=<n>` in verify.txt is the
# instance's count, 1 without a line; it changes time and never what is
# checked. The helper's `cut` deals the property list it wrote into <n> files
# by position, so no shard is listed by hand, and its `partition` then refuses
# the files unless every property is in exactly one. Both run in the static
# checks, once per instance. Each shard's line of the roster and the arguments
# of its run are read from its file, the one `partition` read, and from nowhere
# else. Apalache must check as many state invariants as each run names: a
# shard's own count, and every property and Canary for the canary run. The
# shards as run must add up to the property list. Each pass run that holds
# leaves the names it was given, from its own arguments, in a file, and
# `partition` reads those files after the instance's last shard: every property
# was named in exactly one run that held. The runs made must add up to one
# canary run, the shards and the witnesses of each instance, and the mutants.
# The canary run is never cut: it names every property, once per instance,
# before the instance's first pass run.
#
# The directory is refused if it is itself a symbolic link, and so is
# verify.txt; a patch is refused if it holds a NUL byte; mutants/ may hold no
# entry that is not a regular *.patch file.
#
# A mutant is caught by its named property (point 2) only if: its header names
# one instance the model has and one property it checks, never Canary; the
# patch touches quint/pachinko.qnt alone, applies with exact context under a
# neutral Git configuration, changes the copy, which typechecks and defines the
# named property as the model does; and its run exits 1 with
# `[violation] Found an issue`, `error: found a counterexample`, no
# `error: reached a deadlock`, and one cross-mark line, naming that property.
# The pass, on the unchanged model at the same bound, held for every property,
# each in its shard, before the first mutant runs.
# The set of mutants is the directory: every *.patch under mutants/, and zero
# fails.
#
# The server (point 4). Before every run the OS assigns a free loopback port P
# (a bind to 127.0.0.1 port 0); a P of 8822, the port of runs by hand, is
# refused, so the recipe never uses 8822. P is probed on 127.0.0.1, ::1 and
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
dir=${1:-quint}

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

[ "$start" = "$project_root" ] ||
    fail "run from the repository root, $project_root, as the Justfile does, not $start"
command -v python >/dev/null 2>&1 ||
    fail "python is not on PATH; run the recipe as just verify-quint, in a worktree whose pixi environment is in place"

helper=scripts/verify-quint-model.py

# Git with no system, global or environment configuration, so that no setting
# of the developer's lets a drifted patch apply.
git_neutral() {
    env -u GIT_CONFIG_PARAMETERS -u GIT_CONFIG_COUNT -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE \
        GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
        git -c apply.whitespace=nowarn -c apply.ignoreWhitespace=no "$@"
}

# On exit: a stop with no FAILED line (a signal, or a command set -e ended)
# still prints one, the temporary directory goes, and a failure exits 1. A
# green run has removed it already, before its last line.
on_exit() {
    ex=$1
    if [ "$ex" -ne 0 ] && [ -z "$reported" ]; then
        printf 'verify-quint: FAILED: stopped with status %s before saying why\n' "$ex"
        reported=yes
    fi
    if [ -n "$tmp" ] && ! rm -rf -- "${tmp:?}"; then
        [ -n "$reported" ] ||
            printf 'verify-quint: FAILED: cannot remove the temporary directory %s\n' "$tmp"
        ex=1
    fi
    [ "$ex" -eq 0 ] || ex=1
    exit "$ex"
}

tmp=''
trap 'on_exit "$?"' EXIT
trap 'exit 1' HUP INT TERM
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
bounds=$dir/verify.txt
# The file itself, as the directory and the model are: a link could give the
# bounds of a file outside the directory.
[ ! -L "$bounds" ] || fail "$bounds is a symbolic link: the bounds are a file of $dir itself"
[ -f "$bounds" ] || fail "$bounds is missing"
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
while IFS= read -r num <&3 && { IFS= read -r line <&3 || [ -n "$line" ]; }; do
    case $line in
        *' '*) ;;
        *) fail "$bounds line $num is not '<module> max-steps=<n>' or '<module> pass-shards=<n>': '$line'" ;;
    esac
    name=${line%% *}
    rest=${line#* }
    case $rest in
        *=*) ;;
        *) fail "$bounds line $num is not '<module> max-steps=<n>' or '<module> pass-shards=<n>': '$line'" ;;
    esac
    key=${rest%%=*}
    value=${rest#*=}
    case $key in
        max-steps | pass-shards) ;;
        *[!a-z-]* | '') fail "$bounds line $num is not '<module> max-steps=<n>' or '<module> pass-shards=<n>': '$line'" ;;
        *) fail "$bounds line $num is of a kind this recipe does not know, '$key': '$line'" ;;
    esac
    case $name in
        '' | [!A-Za-z_]* | *[!A-Za-z0-9_]*) fail "$bounds line $num is not '<module> max-steps=<n>' or '<module> pass-shards=<n>': '$line'" ;;
    esac
    case $key=$value in
        max-steps=0) fail "$bounds line $num gives $name a bound of 0: '$line'" ;;
        pass-shards=0) fail "$bounds line $num gives $name a count of 0 pass shards: '$line'" ;;
    esac
    case $value in
        '' | 0* | *[!0-9]*) fail "$bounds line $num is not '<module> max-steps=<n>' or '<module> pass-shards=<n>': '$line'" ;;
    esac
    case $key in
        max-steps) row=bound rows=$tmp/bounds what='bound' ;;
        pass-shards) row=shard rows=$tmp/shards what='count of pass shards' ;;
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

# shard_count <instance>: sets shards to its count of pass shards. Every instance has
# a row, so a row not found is a file not read, and fails. Never call it in a subshell.
shard_count() {
    shards=''
    while IFS= read -r sc_line <&5; do
        [ "${sc_line%% *}" != "$1" ] || shards=${sc_line#* }
    done 5<"$tmp/shards"
    [ -n "$shards" ] || fail "found no count of pass shards for $1 in $tmp/shards"
}

# The pass shards: the helper cuts the property list for each instance, and its
# guard reads back the files the pass runs then read.
pass_runs=0
mkdir "$tmp/cut" "$tmp/ran" || fail "cannot make $tmp/cut and $tmp/ran"
while IFS= read -r inst <&3; do
    shard_count "$inst"
    mkdir "$tmp/cut/$inst" || fail "cannot make $tmp/cut/$inst"
    if python -I -B "$helper" cut "$tmp/properties" "$shards" "$tmp/cut/$inst"; then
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

# The mutants: the directory is the set, read by the helper.
helper mutants "$dir/mutants" "$tmp/mutants.list"
lines "$tmp/mutants.list"
m=$n
printf 'quint/pachinko.qnt\n' >"$tmp/numstat.expected"
: >"$tmp/mutants.run"
mkdir "$tmp/m" || fail "cannot make $tmp/m"
while IFS= read -r slug <&3; do
    patch=$dir/mutants/$slug.patch
    patch_abs=$dir_abs/mutants/$slug.patch
    # A NUL byte fails first: `read` under dash drops it, so a header line such
    # as `# prop<NUL>erty:` would read as `# property:`.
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
    printf '%s %s %s\n' "$slug" "$h_instance" "$h_property" >>"$tmp/mutants.run"
done 3<"$tmp/mutants.list"

if [ "$i" -eq 1 ]; then
    instances_word=instance
else
    instances_word=instances
fi
counts="$i $instances_word, $p properties, $w witnesses, $m mutants"
say "$dir: $counts"

# --- each instance: canary, pass shards, witnesses -------------------------------

while IFS= read -r line <&3; do
    inst=${line%% *}
    bound=${line#* }
    set --
    while IFS= read -r prop <&4; do
        set -- "$@" "$prop"
    done 4<"$tmp/properties"
    say "$inst: max-steps $bound; properties: $*"
    shard_count "$inst"
    k=1
    while [ "$k" -le "$shards" ]; do
        names=''
        while IFS= read -r prop <&4; do
            names="$names${names:+ }$prop"
        done 4<"$tmp/cut/$inst/$k"
        say "$inst: pass $k of $shards: properties: $names"
        k=$((k + 1))
    done

    [ "$#" -eq "$p" ] || fail "$inst: built $# property arguments for $p properties"
    log=$tmp/$inst.canary.log
    run_verify "$inst" "$log" "$model" "$inst" "$bound" --invariants "$@" Canary
    marks "$log"
    others Canary
    if [ -n "$others" ]; then
        report "$inst: violated on the unchanged model: $others"
        sed "s/^/verify-quint:   $mark /" "$tmp/marks" || true
        show "$log"
        exit 1
    fi
    if [ "$st" -eq 1 ] && is_cex "$log" Canary; then
        checked "$log" "$inst" "$((p + 1))"
        say "$inst: Canary violated ($secs s, port $port)"
    elif [ "$st" -eq 0 ] && has_match -E '^\[ok\] No violation found \([0-9]+ms\)\.$' "$log"; then
        report "$inst: Canary was not violated"
        show "$log"
        exit 1
    else
        deadlock "$log"
        report "$inst: the canary run is not a counterexample to Canary$suffix" "exit $st"
        show "$log"
        exit 1
    fi

    passed=0
    mkdir "$tmp/ran/$inst" || fail "cannot make $tmp/ran/$inst"
    k=1
    while [ "$k" -le "$shards" ]; do
        label="$inst: pass $k of $shards"
        shard=$tmp/cut/$inst/$k
        lines "$shard"
        s=$n
        set --
        while IFS= read -r prop <&4; do
            set -- "$@" "$prop"
        done 4<"$shard"
        [ "$s" -gt 0 ] && [ "$#" -eq "$s" ] || fail "$label: built $# property arguments for $s properties"
        log=$tmp/$inst.pass.$k.log
        run_verify "$label" "$log" "$model" "$inst" "$bound" --invariants "$@"
        marks "$log"
        others ''
        if [ -n "$others" ]; then
            report "$label: violated on the unchanged model: $others"
            sed "s/^/verify-quint:   $mark /" "$tmp/marks" || true
            show "$log"
            exit 1
        fi
        if [ "$st" -eq 0 ] && has_match -E '^\[ok\] No violation found \([0-9]+ms\)\.$' "$log"; then
            checked "$log" "$label" "$s"
            say "$label: $s properties hold for $bound steps ($secs s, port $port)"
        else
            deadlock "$log"
            if [ -n "$suffix" ]; then
                report "$label: the pass reached a deadlock" "exit $st"
            else
                report "$label: the pass is not '[ok] No violation found'" "exit $st"
            fi
            show "$log"
            exit 1
        fi
        printf '%s\n' "$@" >"$tmp/ran/$inst/$k" || fail "cannot write $tmp/ran/$inst/$k"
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

    while IFS= read -r witness <&4; do
        log=$tmp/$inst.$witness.log
        run_verify "$inst" "$log" "$model" "$inst" "$bound" --no-invariant --observation="$witness"
        if [ "$st" -eq 0 ] && has_match -E "^\\[observed\\] Observed $witness, which stopped the run \\([0-9]+ms\\)\\.\$" "$log"; then
            say "$inst: $witness reached ($secs s, port $port)"
        elif [ "$st" -eq 1 ] && has_match -E '^\[not observed\] ' "$log"; then
            report "$inst: $witness was not reached within $bound steps"
            show "$log"
            exit 1
        else
            deadlock "$log"
            report "$inst: the run of $witness is not an observation$suffix" "exit $st"
            show "$log"
            exit 1
        fi
    done 4<"$tmp/witnesses"
done 3<"$tmp/bounds"

# --- each mutant ----------------------------------------------------------------

while IFS= read -r line <&3; do
    slug=${line%% *}
    rest=${line#* }
    inst=${rest%% *}
    prop=${rest#* }
    sed -n "s/^$inst //p" "$tmp/bounds" >"$tmp/m/$slug.bound" || fail "cannot read $tmp/bounds"
    IFS= read -r bound <"$tmp/m/$slug.bound" || fail "$slug: no bound for $inst"
    log=$tmp/m/$slug.verify.log
    run_verify "$slug" "$log" "$tmp/m/$slug/quint/pachinko.qnt" "$inst" "$bound" --invariants "$prop"
    if [ "$st" -eq 1 ] && is_cex "$log" "$prop"; then
        say "$slug: caught by $prop ($secs s, port $port)"
    elif [ "$st" -eq 0 ] && has_match -E '^\[ok\] No violation found \([0-9]+ms\)\.$' "$log"; then
        report "$slug: survives: $prop held for $bound steps" "if another property catches it, the patch names the wrong one"
        show "$log"
        exit 1
    else
        deadlock "$log"
        report "$slug: not a counterexample to $prop$suffix" "exit $st"
        show "$log"
        exit 1
    fi
done 3<"$tmp/mutants.run"

# --- the report -------------------------------------------------------------------

expected=$((i * (1 + w) + pass_runs + m))
[ "$runs" -eq "$expected" ] || fail "made $runs runs, not the $expected that $counts and $pass_runs pass shards need"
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
        [ "${rest#* }" != "$prop" ] || tested=yes
    done 4<"$tmp/mutants.run"
    [ "$tested" = yes ] || untested="$untested${untested:+ }$prop"
done 3<"$tmp/properties"
say "not mutation-tested: ${untested:-none}"
t_end=$(date +%s) || fail "cannot read the clock"
# The temporary directory goes before the last line, so a green last line is
# never followed by a failure.
gone=$tmp
tmp=''
rm -rf -- "${gone:?}" || fail "cannot remove the temporary directory $gone"
say "$dir: verified in $((t_end - t_start)) s: $counts, $runs runs"
