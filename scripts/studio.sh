#!/bin/sh
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
# grep reads GREP_OPTIONS, which could make the guard below pass (-x); a function
# exported to /bin/sh cannot shadow `unset`.
unset GREP_OPTIONS
/usr/bin/env | /usr/bin/grep -q '^BASH_FUNC_'
case $? in
    1) ;;
    0)
        printf '%s\n' 'just studio: refused: the environment exports a shell function (BASH_FUNC_...), which /bin/sh would run in place of a command of this script; unset it, then run again' >&2
        exit 1
        ;;
    *)
        printf '%s\n' 'just studio: refused: cannot read the environment to check it for an exported shell function' >&2
        exit 1
        ;;
esac
# `just studio up|status|stop|down` (decision 0023): Quint Studio's `serve`, from the
# AppImage .tools/quint-studio/ holds, in this worktree's own smolvm machine, reached on
# host loopback only. Every smolvm command goes through scripts/smolvm.sh, the launcher
# `just smolvm` runs, so QS02's state, lock and environment checks hold for each; this
# script makes neither the state directory nor its link. Only the printed lines below go
# to standard output; everything else goes to standard error, prefixed `just studio: `.
#
# The machine, pachinko-studio-<worktree>-<hash>, is made from tools/quint-studio/Smolfile
# (refused unless its settings are exactly the approved ones) with one mount list, the
# layout: the worktree read-only, each writable subdirectory read-write, the common git
# directory read-only, refused when it lies inside the worktree, Studio's data directory
# read-write, and the empty directory .tools/studio-empty/ read-only over each hidden
# path. Its length is held to the budget (QS01 claim 16). Studio's data directory,
# ~/Library/Caches/pachinko/studio/<worktree>-<hash>/data, outlives the machine, so
# `down` keeps the sign-in; it is bound to its worktree by the identity record beside it,
# never adopted without a valid one, and never deleted here. A machine is identified by
# the digest of everything it was made from, recorded beside its smolvm state and on the
# machine as a label: a machine with another digest is refused until `down` and `up`.
#
# up      refuses, before any lock of its own, a bad STUDIO_UI_PORT (1024-65535, not
#         7000), another host than macOS on arm64 and a host without Rosetta; then under
#         the Studio install lock (fd 6) both installs' --check, the budget, the layout
#         (no symbolic link or other type at a mount point or its ancestors, no root .env
#         or .env.* but .env.example, no .cache, no hard link under a writable
#         subdirectory or Studio's data directory), the data directory's identity and an
#         empty host instances/, the Smolfile and the digest. A new machine gets a port
#         (searched in 7100-7199, or STUDIO_UI_PORT, under the shared port lock, fd 7),
#         is created, started, provisioned once (tools/quint-studio/provision.sh) and
#         checked in the guest before every serve; a stopped one is started on its
#         recorded port; a running one is confirmed and reused. Then `serve` starts, the
#         UI is waited for, the machine is confirmed (its listing, its port record, the
#         guest checks, the token, every listener on the port its own, 401 without the
#         token and 200 with it, Studio's data root), the port is recorded, and the URL
#         and port lines are printed. Another process's listener on the port is a
#         collision, never a machine failure: a machine made in this run is deleted and,
#         for a searched port, the search goes on from the next one. Every refusal goes
#         through one cleanup, which stops this worktree's machine whenever smolvm lists
#         it running; when the launcher refuses every call, it says the machine may still
#         be serving and what to run.
# status  says whether the machine exists and runs, the pinned version and, running,
#         the URL, the port and the publisher's pid, after the same confirmation. It
#         makes nothing, refusing when the launcher would make its state lock, and never
#         starts or stops anything.
# stop    stops the machine and keeps it, its records and the data directory.
# down    deletes the machine and its records, keeps the data directory, and prints the
#         guarded command that deletes it, after its identity check; it never runs it.
# mcp     the command of Quint Studio's MCP server on standard input and output (QS05,
#         decision 0023). It makes, boots and changes nothing, and prints nothing on
#         standard output. First CLAUDE_PROJECT_DIR must name this worktree; then, under
#         the Studio install lock (fd 6), which it keeps for the whole session, it runs
#         status's checks without reading the token: the state, the stamps, the listing
#         (running), the layout, the digest, the attested listing, and the guest's
#         recheck, its loops serve process and the serve up started for this worktree.
#         Those run in one subshell whose two streams it captures. A failure is one line on
#         standard error, exit 1 (a refusal of QS02's launcher is passed on as it is);
#         otherwise it execs QS02's launcher on `machine exec -i` of Studio's `mcp`, with
#         serve's HOME, OWD and CBM_CACHE_DIR, so any code graph cache it opens is the
#         bound one, and with standard input kept, so the launcher's sentinel is the one
#         line it adds.
#
# The token is held in one shell variable: never in a file on the host, never in an
# argument of a host process (curl reads the URL on standard input), never on standard
# error; guest lines passed on are redacted. In the guest it lives only on tmpfs.
#
# PATH is fixed on the first line, GREP_OPTIONS cleared and an exported shell function
# refused next. The root is found with builtins only; every helper is named by its
# absolute path, Python by the pixi path, run as `python -I -B -c "$helper"` for every
# lstat, O_NOFOLLOW read, hash, JSON parse, exclusive write and port read. Every child
# runs with descriptors 5, 6 and 7 closed, but for the one a lock is being taken on.
# Changing a Studio machine by hand with `just smolvm`, or running `just smolvm` on it
# while `just studio` runs, is unsupported (decision 0023): `down` then `up` rebuilds it.
set -eu
umask 077

case $0 in
    */*) here=${0%/*} ;;
    *) here=. ;;
esac
CDPATH='' cd -P -- "$here/.." || exit 1
root=$(pwd -P)
cd -- "$root"
LC_ALL=C
export LC_ALL

# The constants, each on one line.
rosetta=/Library/Apple/usr/libexec/oah/RosettaLinux/rosetta
lsof=/usr/sbin/lsof
writable='quint-specs'
hidden='ai_tmp .claude .codex'
budget=12
range_first=7100
range_last=7199
guest_port=7000
guest_data=/root/.local/share/co.quint.studio
wait_limit=120
approved='{"image": "docker.io/library/debian@sha256:ab3b3c8c5159eebfca4376430132d53c4d425f869c765ecbe47177a030da575d", "rosetta": true, "cpus": 4, "memory": 8192, "net": true, "auto_ports": false, "network": {"block_private": true, "deny_cidrs": ["127.0.0.0/8", "::/0"]}}'

py=$root/.pixi/envs/default/bin/python
smolfile=$root/tools/quint-studio/Smolfile
E=$root/.tools/studio-empty
nl='
'

usage() {
    printf '%s\n' 'usage: just studio up|status|stop|down|mcp' >&2
    exit 2
}

[ $# -eq 1 ] || usage
action=$1
case $action in
    up | status | stop | down | mcp) ;;
    *) usage ;;
esac

cleaning=no
held6=no
held7=no
N=''
state_dir=''

say() {
    printf 'just studio: %s\n' "$*" >&2
}

# Every refusal: the message, then, for up, the cleanup, then exit 1.
refuse() {
    printf 'just studio: %s\n' "$*" >&2
    if [ "$action" = up ] && [ "$cleaning" = no ]; then
        cleaning=yes
        cleanup
    fi
    exit 1
}

# An exit of up through a failed command that no check caught still gets the cleanup.
on_exit() {
    e_rc=$?
    if [ "$e_rc" -ne 0 ] && [ "$action" = up ] && [ "$cleaning" = no ]; then
        cleaning=yes
        printf 'just studio: refused: a command failed unexpectedly (exit %s, above)\n' "$e_rc" >&2
        cleanup
        exit 1
    fi
}
trap on_exit EXIT
trap 'refuse "interrupted by a signal"' HUP INT TERM

[ -f "$py" ] && [ -x "$py" ] || {
    cleaning=yes
    refuse "pixi's Python, $py, is missing; run just initialize (or just sync)"
}

# The checks that need lstat, fstat, the user database, O_EXCL, TOML, JSON or a socket,
# in one program run as `python -I -B -c "$helper" <command> <arguments>`. Each command
# exits 0 when the check holds, 1 with its reason on standard error when it does not
# (free, holders and own: 3 when the lsof read itself fails), and 2 on an unexpected
# error, which callers treat as a refusal too. ident, dir, file, mklock, fd, write-new,
# link and id are scripts/smolvm.sh's.
helper='
import hashlib, json, os, pwd, re, shlex, socket, stat, subprocess, sys

def no(message):
    sys.stderr.write(message + "\n")
    sys.exit(1)

def lsof_failed(message):
    sys.stderr.write(message + "\n")
    sys.exit(3)

def owned(st):
    return st.st_uid == os.getuid()

def ident(path):
    base = os.path.basename(path).lower()
    name = re.sub(r"[^a-z0-9-]", "-", base)
    digest = hashlib.sha256(path.encode("utf-8", "surrogateescape")).hexdigest()[:8]
    return name, digest

def read_nofollow(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        st = os.fstat(handle.fileno())
        if not stat.S_ISREG(st.st_mode):
            no(path + " is not a regular file")
        if not owned(st):
            no(path + " is not owned by you")
        if st.st_nlink != 1:
            no(path + " has %d links, not 1" % st.st_nlink)
        return handle.read()

def keyvals(path, keys):
    text = read_nofollow(path).decode("utf-8", "surrogateescape")
    if not text.endswith("\n"):
        no(path + " does not end with a newline")
    fields = {}
    for line in text[:-1].split("\n"):
        key, sep, value = line.partition("=")
        if not sep or key not in keys:
            no(path + " holds a line that is not " + ", ".join(k + "=" for k in keys) + ": " + repr(line)[:200])
        if key in fields:
            no(path + " holds " + key + "= more than once")
        fields[key] = value
    for key in keys:
        if key not in fields:
            no(path + " lacks " + key + "=")
    return fields

def same(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b

def walk(top):
    device = os.lstat(top).st_dev
    def raise_error(error):
        raise error
    for directory, dirs, files in os.walk(top, onerror=raise_error):
        for name in dirs + files:
            path = os.path.join(directory, name)
            st = os.lstat(path)
            if st.st_dev != device:
                no(path + " is on another filesystem than " + top + " (a mount point under it); unmount it, then run again")
            yield path, st

def listing():
    rows = json.loads(sys.stdin.read())
    if not isinstance(rows, list):
        no("the listing is not a JSON list")
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str):
            no("the listing holds a row without a name: " + repr(row)[:200])
    return rows

def port_read(lsof, ports):
    for attempt in range(5):
        control = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        control.bind(("127.0.0.1", 0))
        control.listen(1)
        mine = control.getsockname()[1]
        if mine not in ports:
            break
        control.close()
    else:
        lsof_failed("the port read could not bind a control port outside the ports it reads in 5 tries, so lsof (" + lsof + ") was not run")
    # lsof takes at most 100 addresses after -i, so the ports go in groups of 50, each
    # group read with the control port, which every read must list.
    found = []
    for start in range(0, len(ports), 50):
        group = ports[start:start + 50]
        spec = "-iTCP:" + ",".join(str(p) for p in [mine] + group)
        try:
            run = subprocess.run([lsof, "-nP", spec, "-sTCP:LISTEN", "-Fpn"], stdin=subprocess.DEVNULL, capture_output=True)
        except OSError as error:
            lsof_failed("the port read could not run lsof (" + lsof + "): " + str(error))
        if run.returncode != 0 or run.stderr:
            control.close()
            lsof_failed("the port read with lsof (" + lsof + ") failed: exit %d, %d bytes on its standard error" % (run.returncode, len(run.stderr)))
        read, pid = [], None
        for line in run.stdout.decode("utf-8", "replace").split("\n"):
            if not line or line[0] == "f":
                continue
            if line[0] == "p" and line[1:].isdigit():
                pid = int(line[1:])
            elif line[0] == "n" and pid is not None:
                port = line[1:].rpartition(":")[2]
                if not port.isdigit():
                    control.close()
                    lsof_failed("the port read with lsof (" + lsof + ") gave a name without a port: " + repr(line)[:200])
                read.append((int(port), pid, line[1:]))
            else:
                control.close()
                lsof_failed("the port read with lsof (" + lsof + ") gave a line it cannot parse: " + repr(line)[:200])
        if not any(p == mine and q == os.getpid() for p, q, n in read):
            control.close()
            lsof_failed("the port read with lsof (" + lsof + ") did not list its own control port %d, so its silence about the others proves nothing" % mine)
        found.extend(read)
    control.close()
    return [(p, q, n) for p, q, n in found if p in ports]

def publisher(lsof, pid, port):
    try:
        run = subprocess.run([lsof, "-nP", "-a", "-p", str(pid), "-iTCP", "-sTCP:LISTEN", "-F", "n"], stdin=subprocess.DEVNULL, capture_output=True)
    except OSError as error:
        lsof_failed("the read of the publisher listeners could not run lsof (" + lsof + "): " + str(error))
    if run.returncode != 0 or run.stderr:
        return "the read of the listeners of pid %d with lsof (%s) gave exit %d and %d bytes on its standard error" % (pid, lsof, run.returncode, len(run.stderr))
    names = sorted(set(line[1:] for line in run.stdout.decode("utf-8", "replace").split("\n") if line.startswith("n")))
    want = sorted(["127.0.0.1:%d" % port, "[::1]:%d" % port])
    if names != want:
        return "the publisher, pid %d, listens on %s, not exactly %s" % (pid, ", ".join(names) or "nothing", ", ".join(want))
    return ""

command, args = sys.argv[1], sys.argv[2:]
try:
    if command == "home":
        print(pwd.getpwuid(os.getuid()).pw_dir)
    elif command == "ident":
        name, digest = ident(args[0])
        print(name + "-" + digest)
        print(digest)
    elif command == "lexists":
        try:
            os.lstat(args[0])
        except FileNotFoundError:
            print("absent")
        else:
            print("present")
    elif command == "dir":
        path, exact = args[0], args[1] if len(args) > 1 else ""
        st = os.lstat(path)
        if stat.S_ISLNK(st.st_mode):
            no(path + " is a symbolic link; remove the link itself, not its target")
        if not stat.S_ISDIR(st.st_mode):
            no(path + " is not a directory")
        if not owned(st):
            no(path + " is not owned by you")
        mode = stat.S_IMODE(st.st_mode)
        if exact and mode != int(exact, 8):
            no(path + " has mode %04o, not %s; run chmod %s %s" % (mode, exact, exact.lstrip("0"), path))
        if mode & 0o022:
            no(path + " is writable by its group or by others (mode %04o)" % mode)
    elif command == "realdir":
        st = os.lstat(args[0])
        if stat.S_ISLNK(st.st_mode):
            no(args[0] + " is a symbolic link; remove the link itself, not its target")
        if not stat.S_ISDIR(st.st_mode):
            no(args[0] + " is not a directory")
        if not owned(st):
            no(args[0] + " is not owned by you")
    elif command == "devino":
        st = os.lstat(args[0])
        print("%d:%d" % (st.st_dev, st.st_ino))
    elif command == "empty":
        if os.listdir(args[0]):
            no(args[0] + " is not empty")
    elif command == "file":
        st = os.lstat(args[0])
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
            no(args[0] + " is not a regular file")
        if not owned(st):
            no(args[0] + " is not owned by you")
        if st.st_nlink != 1:
            no(args[0] + " has %d links, not 1" % st.st_nlink)
    elif command == "mklock":
        try:
            fd = os.open(args[0], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
    elif command == "fd":
        path, number = args[0], int(args[1])
        held, named = os.fstat(number), os.lstat(path)
        if not stat.S_ISREG(held.st_mode) or not owned(held) or held.st_nlink != 1:
            no("the descriptor locked is not a regular file of yours with one link")
        if stat.S_ISLNK(named.st_mode) or not stat.S_ISREG(named.st_mode):
            no(path + " is no longer a regular file")
        if (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino):
            no(path + " was replaced between its check and its lock")
    elif command == "write-new":
        path, staged = args[0], args[0] + ".new"
        fd = os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as handle:
            handle.write(args[1])
            handle.flush()
            os.fsync(handle.fileno())
        os.link(staged, path, follow_symlinks=False)
        os.unlink(staged)
    elif command == "write-replace":
        # Written whole to <path>.new (a leftover regular .new is removed first), then
        # renamed over <path>, which must be absent or a regular file.
        path, staged = args[0], args[0] + ".new"
        for name in (staged, path):
            try:
                st = os.lstat(name)
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(st.st_mode):
                no(name + " is not a regular file")
        try:
            os.unlink(staged)
        except FileNotFoundError:
            pass
        fd = os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as handle:
            handle.write(args[1])
            handle.flush()
            os.fsync(handle.fileno())
        os.rename(staged, path)
    elif command == "remove":
        for path in args:
            try:
                st = os.lstat(path)
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(st.st_mode):
                no(path + " is not a regular file, so it was not removed")
            os.unlink(path)
    elif command == "link":
        path, target = args[0], args[1]
        st = os.lstat(path)
        if not stat.S_ISLNK(st.st_mode):
            no(path + " is not a symbolic link")
        if not owned(st):
            no(path + " is not owned by you")
        if os.readlink(path) != target:
            no(path + " points to " + os.readlink(path) + ", not " + target)
    elif command == "id":
        fd = os.open(args[0], os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as handle:
            text = handle.read().decode("ascii", "replace")
        if not re.fullmatch(r"[0-9a-f]{32}\n", text):
            no(args[0] + " does not hold one line of 32 lowercase hex digits")
        print(text[:-1])
    elif command == "one-fs":
        for path, st in walk(args[0]):
            pass
    elif command == "gitdir":
        w = args[0]
        dotgit = os.path.join(w, ".git")
        st = os.lstat(dotgit)
        if stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode):
            no(w + " is the primary checkout (its .git is a directory), whose git directory the guest would mount; run just studio from a worktree of it")
        text = read_nofollow(dotgit).decode("utf-8", "surrogateescape")
        found = re.fullmatch(r"gitdir: (/[^\n]*)\n", text)
        if not found:
            no(dotgit + " does not hold one line gitdir: <absolute path>")
        gitdir = found.group(1)
        if os.path.realpath(gitdir) != gitdir:
            no(gitdir + ", the git directory " + dotgit + " names, is not its own real path (a symbolic link on it is refused)")
        common = read_nofollow(os.path.join(gitdir, "commondir")).decode("utf-8", "surrogateescape")
        if not common.endswith("\n") or "\n" in common[:-1] or not common[:-1]:
            no(os.path.join(gitdir, "commondir") + " does not hold one line")
        g = os.path.normpath(os.path.join(gitdir, common[:-1]))
        if os.path.realpath(g) != g:
            no(g + ", the common git directory, is not its own real path (a symbolic link on it is refused)")
        st = os.lstat(g)
        if not stat.S_ISDIR(st.st_mode) or not owned(st):
            no(g + ", the common git directory, is not a directory of yours")
        print(g)
    elif command == "layout":
        w = args[0]
        for rel in args[1].split():
            parts = rel.split("/")
            if any(part in ("", ".", "..") for part in parts):
                no(rel + " is not a plain path below the worktree")
            path = w
            for part in parts:
                path = os.path.join(path, part)
                try:
                    st = os.lstat(path)
                except FileNotFoundError:
                    break
                if stat.S_ISLNK(st.st_mode):
                    no(path + " is a symbolic link, where the machine mounts a directory; remove the link itself, not its target, then run just studio up again")
                if not stat.S_ISDIR(st.st_mode):
                    no(path + " is not a directory, where the machine mounts one; move it away, then run just studio up again")
                if not owned(st):
                    no(path + " is not owned by you")
    elif command == "envfiles":
        for name in sorted(os.listdir(args[0])):
            if (name == ".env" or name.startswith(".env.")) and name != ".env.example":
                print(name.replace("\n", "?"))
    elif command == "hardlinks":
        for path, st in walk(args[0]):
            if stat.S_ISREG(st.st_mode) and st.st_nlink != 1:
                q, c = shlex.quote(path), shlex.quote(path + ".copy")
                no(path + " has %d links: the guest writes there, and a hard link would let it write the same file at its other names; break the link by making this name a copy of its own, keeping every other name: /bin/cp -p " % st.st_nlink + q + " " + c + " && /bin/mv " + c + " " + q + ", then run just studio up again")
    elif command == "executables":
        for path, st in walk(args[0]):
            if stat.S_ISREG(st.st_mode) and st.st_mode & 0o111:
                print(os.path.relpath(path, args[0]).replace("\n", "?"))
    elif command == "identity":
        s, w, wid = args
        st = os.lstat(s)
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode) or not owned(st):
            no(s + " is not a directory of yours (a symbolic link is refused)")
        record = os.path.join(s, "identity")
        try:
            rst = os.lstat(record)
        except FileNotFoundError:
            no("its identity record " + record + " is missing")
        if stat.S_ISLNK(rst.st_mode):
            no("its identity record " + record + " is a symbolic link")
        fields = keyvals(record, ("path", "id"))
        if fields["path"] != w or fields["id"] != wid:
            no("its identity record says path=" + fields["path"] + " id=" + fields["id"] + ", not this worktree (" + w + ", id " + wid + ")")
        data = os.path.join(s, "data")
        try:
            dst = os.lstat(data)
        except FileNotFoundError:
            no(data + " is missing")
        if stat.S_ISLNK(dst.st_mode) or not stat.S_ISDIR(dst.st_mode) or not owned(dst):
            no(data + " is not a directory of yours (a symbolic link is refused)")
    elif command == "instances":
        try:
            st = os.lstat(args[0])
        except FileNotFoundError:
            sys.exit(0)
        if stat.S_ISLNK(st.st_mode):
            no(args[0] + " is a symbolic link")
        if not stat.S_ISDIR(st.st_mode) or not owned(st):
            no(args[0] + " is not a directory of yours")
        names = os.listdir(args[0])
        if names:
            no(args[0] + " is not empty (%d entries)" % len(names))
    elif command == "stamp":
        fields = keyvals(args[0], args[1:])
        for key in args[1:]:
            print(fields[key])
    elif command == "record":
        try:
            os.lstat(args[0])
        except FileNotFoundError:
            print("absent")
            sys.exit(0)
        fields = keyvals(args[0], args[1:])
        print("present")
        for key in args[1:]:
            if "\n" in fields[key]:
                no(args[0] + " holds a newline in " + key + "=")
            print(fields[key])
    elif command == "sha":
        print(hashlib.sha256(read_nofollow(args[0])).hexdigest())
    elif command == "smolfile":
        import tomllib
        data = read_nofollow(args[0])
        try:
            parsed = tomllib.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
            no(args[0] + " is not valid TOML: " + str(error).replace("\n", " "))
        if not same(parsed, json.loads(args[1])):
            no(args[0] + " does not hold exactly the approved settings (decision 0023), so it is refused: it holds " + json.dumps(parsed, sort_keys=True, default=str)[:600])
        print(hashlib.sha256(data).hexdigest())
    elif command == "digest":
        print(hashlib.sha256(args[0].encode("utf-8", "surrogateescape")).hexdigest())
    elif command == "machine":
        name, guest = args[0], int(args[1])
        rows = [row for row in listing() if row["name"] == name]
        if not rows:
            print("absent")
            sys.exit(0)
        if len(rows) > 1:
            no("the listing holds %d machines named %s" % (len(rows), name))
        row = rows[0]
        state = row.get("state")
        pid = row.get("pid")
        maps = row.get("port_mappings")
        port = "-"
        if isinstance(maps, list) and len(maps) == 1 and isinstance(maps[0], dict):
            if maps[0].get("guest") == guest and maps[0].get("protocol") == "tcp" and type(maps[0].get("host")) is int:
                port = str(maps[0]["host"])
        labels = row.get("labels")
        label = labels.get("pachinko-studio-digest") if isinstance(labels, dict) else None
        print("listed")
        print(state if isinstance(state, str) and re.fullmatch(r"[a-z_]+", state) else "-")
        print(pid if type(pid) is int and pid > 0 else "-")
        print(port)
        print(label if isinstance(label, str) and re.fullmatch(r"[0-9a-f]{64}", label) else "-")
    elif command == "attest":
        name, settings, port, digest, layout, guest = args[0], json.loads(args[1]), int(args[2]), args[3], args[4], int(args[5])
        rows = [row for row in listing() if row["name"] == name]
        if len(rows) != 1:
            no("the listing holds %d machines named %s, not 1" % (len(rows), name))
        row = rows[0]
        folders = []
        for line in layout.split("\n"):
            host, guest_path, mode = line.split(":")
            folders.append({"guest": guest_path, "host": host, "mode": mode})
        wanted = [
            ("image", settings["image"]),
            ("cmd", []),
            ("entrypoint", []),
            ("network", True),
            ("block_private", []),
            ("disks", []),
            ("cpus", settings["cpus"]),
            ("memory_mib", settings["memory"]),
            ("credentials", []),
            ("health_cmd", None),
            ("restart_policy", "never"),
            ("ports", 1),
            ("port_mappings", [{"guest": guest, "host": port, "protocol": "tcp"}]),
            ("mounts", len(folders)),
            ("shared_folders", folders),
            ("labels", {"pachinko-studio-digest": digest}),
        ]
        for key, want in wanted:
            if key not in row:
                no("the listing of " + name + " has no " + key)
            if not same(row[key], want):
                no("the listing of " + name + " has " + key + " " + json.dumps(row[key])[:400] + ", not " + json.dumps(want)[:400])
        if "auto_ports" in row:
            no("the listing of " + name + " shows auto_ports, so smolvm publishes ports of its own accord")
    elif command == "free":
        ports = [int(p) for p in args[1].split()]
        found = port_read(args[0], ports)
        for port in ports:
            pids = sorted(set(q for p, q, n in found if p == port))
            if not pids:
                print(port)
                sys.exit(0)
            if len(ports) == 1:
                print(",".join(str(q) for q in pids))
        sys.exit(1)
    elif command == "holders":
        port = int(args[1])
        found = port_read(args[0], [port])
        print(",".join(str(q) for q in sorted(set(q for p, q, n in found))))
    elif command == "own":
        lsof, port, pid = args[0], int(args[1]), int(args[2])
        found = port_read(lsof, [port])
        others = sorted(set(q for p, q, n in found if q != pid))
        if others:
            print("collision " + ",".join(str(q) for q in others))
            sys.exit(1)
        if not found:
            print("check no process listens on port %d" % port)
            sys.exit(1)
        names = sorted(set(n for p, q, n in found))
        want = sorted(["127.0.0.1:%d" % port, "[::1]:%d" % port])
        if names != want:
            print("check port %d is listened on at %s, not exactly %s" % (port, ", ".join(names), ", ".join(want)))
            sys.exit(1)
        why = publisher(lsof, pid, port)
        if why:
            print("check " + why)
            sys.exit(1)
    else:
        sys.stderr.write("unknown helper command " + command + "\n")
        sys.exit(2)
except OSError as error:
    sys.stderr.write(str(error) + "\n")
    sys.exit(2)
except (ValueError, KeyError, IndexError, TypeError) as error:
    sys.stderr.write(type(error).__name__ + ": " + str(error) + "\n")
    sys.exit(2)
'

h() {
    "$py" -I -B -c "$helper" "$@" 5<&- 6<&- 7<&-
}

# The commands run in the guest, as `/bin/sh -c "$guest" guest <mode> <arguments>`, always
# under `/usr/bin/env -i` with a fixed environment. The check modes take <digest>
# <studio-sha256> <W> <data> <hidden guest paths...>. Each failure exits with its own
# status (guest_why below); nothing they print holds the token but the token mode.
# shellcheck disable=SC2016 # the guest's sh expands these, not this one
guest='
set -u
nl="
"
say() {
    printf "%s\n" "guest: $*" >&2
}
mode=$1
shift
empty() {
    l=$(find "$1" -mindepth 1 -maxdepth 1 -printf x) || {
        say "cannot list $1"
        exit "$2"
    }
    [ -z "$l" ] || {
        say "$1 is not empty"
        exit "$2"
    }
}
tmpfs() {
    t=$(stat -f -c %T "$1") || {
        say "cannot read the filesystem of $1"
        exit "$2"
    }
    [ "$t" = tmpfs ] || {
        say "$1 is on $t, not tmpfs"
        exit "$2"
    }
}
args() {
    [ $# -ge 4 ] || {
        say "too few arguments"
        exit 2
    }
    digest=$1 sha=$2 W=$3 data=$4
}
record() {
    r=/root/.pachinko-studio/provisioned
    [ -f "$r" ] && [ ! -L "$r" ] || {
        say "there is no completion record $r: provisioning never finished"
        exit 10
    }
    v=$(cat "$r") || exit 10
    case "$nl$v$nl" in
        *"${nl}digest=$digest$nl"*) ;;
        *)
            say "the completion record $r is not for this digest"
            exit 10
            ;;
    esac
    x=/opt/quint-studio/extracted-from.sha256
    [ -f "$x" ] && [ ! -L "$x" ] || {
        say "there is no extraction stamp $x"
        exit 11
    }
    v=$(cat "$x") || exit 11
    [ "$v" = "$sha" ] || {
        say "the extraction stamp $x is not the pinned SHA-256"
        exit 12
    }
}
noswap() {
    [ ! -e /proc/swaps ] && [ ! -L /proc/swaps ] || {
        say "/proc/swaps exists: this kernel can swap, which these checks refuse"
        exit 14
    }
}
hidden() {
    for p in "$@"; do
        [ -d "$p" ] || {
            say "the hidden path $p is not a directory"
            exit 15
        }
        empty "$p" 15
    done
}
ipv6() {
    n=$(awk "\$1 == \"00000000000000000000000000000000\" && \$2 == \"00\" && \$NF != \"lo\" { n++ } END { print n + 0 }" /proc/net/ipv6_route) || {
        say "cannot read /proc/net/ipv6_route"
        exit 16
    }
    [ "$n" = 0 ] || {
        say "the guest has an IPv6 default route (Open point 11)"
        exit 16
    }
    n=$(awk "\$4 == \"00\" || \$1 ~ /^f[cd]/ { n++ } END { print n + 0 }" /proc/net/if_inet6) || {
        say "cannot read /proc/net/if_inet6"
        exit 16
    }
    [ "$n" = 0 ] || {
        say "the guest has a global or unique-local IPv6 address (Open point 11)"
        exit 16
    }
}
bound() {
    a=$(stat -c %d:%i:%u "$data/codebase-memory") || exit 19
    b=$(stat -c %d:%i:%u /root/.pachinko-studio/codebase-memory) || exit 19
    [ "$a" = "$b" ] && [ "${a##*:}" = 0 ] || {
        say "$data/codebase-memory is not the bind mount of /root/.pachinko-studio/codebase-memory"
        exit 19
    }
}
recheck() {
    record
    [ -d /run/pachinko-studio ] || {
        say "/run/pachinko-studio is missing"
        exit 13
    }
    tmpfs /run/pachinko-studio 13
    tmpfs "$data/instances" 18
    noswap
    bound
    hidden "$@"
    ipv6
}
case $mode in
    provision)
        [ $# -eq 7 ] || {
            say "provision takes 7 arguments"
            exit 2
        }
        s=/root/.pachinko-studio
        [ -d "$s" ] || mkdir -m 0700 "$s" || exit 1
        rm -f "$s/provision.sh"
        cp "$1/tools/quint-studio/provision.sh" "$s/provision.sh" || exit 1
        got=$(sha256sum <"$s/provision.sh" | cut -c1-64)
        [ "$got" = "$6" ] || {
            say "the copy of provision.sh has SHA-256 $got, not the $6 up computed"
            exit 1
        }
        rc=0
        /bin/sh "$s/provision.sh" "$1" "$2" "$3" "$4" "$5" "$7" || rc=$?
        if [ "$rc" -ne 0 ]; then
            tail -n 20 "$s/provision.log" >&2
            exit "$rc"
        fi
        ;;
    prepare)
        args "$@"
        shift 4
        record
        mkdir -m 0700 /run/pachinko-studio || {
            say "/run/pachinko-studio exists already, so it is not fresh"
            exit 13
        }
        tmpfs /run/pachinko-studio 13
        noswap
        hidden "$@"
        ipv6
        g=/root/.pachinko-studio/git-calls.log
        if [ -f "$g" ]; then
            size=$(wc -c <"$g") || exit 20
            if [ "$size" -gt 4194304 ]; then
                mv -f "$g" "$g.1" || exit 20
            fi
        fi
        mkdir -p -m 0700 "$data/instances" || exit 17
        empty "$data/instances" 17
        mount -t tmpfs -o mode=0700,size=16m tmpfs "$data/instances" || exit 18
        tmpfs "$data/instances" 18
        mkdir -p -m 0700 "$data/codebase-memory" /root/.pachinko-studio/codebase-memory || exit 19
        mount --bind /root/.pachinko-studio/codebase-memory "$data/codebase-memory" || exit 19
        bound
        ;;
    recheck)
        args "$@"
        shift 4
        recheck "$@"
        ;;
    serve)
        args "$@"
        shift 4
        cd /run/pachinko-studio || exit 13
        set -C
        exec >/run/pachinko-studio/serve.log 2>&1
        recheck "$@"
        printf "%s\n" "$$" >/run/pachinko-studio/serve.pid || exit 21
        exec /opt/quint-studio/squashfs-root/AppRun serve --bind 0.0.0.0 --port 7000 --trust-folder "$W"
        ;;
    token)
        sed -n "s|^[[:space:]]*from this machine:[[:space:]]*http://127\.0\.0\.1:7000/?token=\([0-9a-f]\{64\}\)\$|\1|p" /run/pachinko-studio/serve.log || exit 21
        ;;
    tail)
        tail -n 20 /run/pachinko-studio/serve.log || exit 21
        ;;
    environ)
        args "$@"
        tmpfs "$data/instances" 18
        l=$(find "$data/instances" -mindepth 1 -maxdepth 1 -printf x) || exit 21
        [ -n "$l" ] || {
            say "Studio has written no instance record under $data/instances"
            exit 21
        }
        pid=""
        for p in /proc/[0-9]*; do
            c=$( { tr "\0" "\n" <"$p/cmdline"; } 2>/dev/null) || continue
            a0=${c%%"$nl"*}
            r=${c#*"$nl"}
            a1=${r%%"$nl"*}
            case $a0 in
                */resources/loops) [ "$a1" = serve ] || continue ;;
                *) continue ;;
            esac
            [ -z "$pid" ] || {
                say "more than one loops serve process runs"
                exit 21
            }
            pid=${p#/proc/}
        done
        [ -n "$pid" ] || {
            say "no loops serve process runs"
            exit 21
        }
        v=$(tr "\0" "\n" <"/proc/$pid/environ") || {
            say "cannot read the environment of the loops process"
            exit 21
        }
        for pair in "QUINT_STUDIO_DATA_DIR=$data" "CBM_CACHE_DIR=/root/.pachinko-studio/codebase-memory"; do
            k=${pair%%=*}
            case "$nl$v$nl" in
                *"$nl$pair$nl"*) ;;
                *)
                    say "the loops process has no $pair"
                    exit 21
                    ;;
            esac
            r=${v#*"$k="}
            case "$r" in
                *"$nl$k="*)
                    say "the loops process has $k more than once"
                    exit 21
                    ;;
            esac
        done
        ;;
    served)
        args "$@"
        p=$(cat /run/pachinko-studio/serve.pid) || {
            say "cannot read /run/pachinko-studio/serve.pid"
            exit 21
        }
        case $p in
            "" | *[!0-9]*)
                say "/run/pachinko-studio/serve.pid holds no pid"
                exit 21
                ;;
        esac
        c=$( { tr "\0" "\n" <"/proc/$p/cmdline"; } 2>/dev/null) || {
            say "the serve process $p is not running"
            exit 21
        }
        case "$nl$c$nl" in
            *"${nl}serve$nl"*"${nl}--trust-folder$nl$W$nl"*) ;;
            *)
                say "the process $p is not the serve up started for $W"
                exit 21
                ;;
        esac
        ;;
    *)
        say "unknown mode $mode"
        exit 2
        ;;
esac
'

# The message for each status the guest commands exit with.
guest_why() {
    case $1 in
        10) printf '%s' "the guest's completion record is missing or is not for this digest (provisioning did not finish)" ;;
        11) printf '%s' "the guest's extraction stamp is missing" ;;
        12) printf '%s' "the guest's extraction stamp differs from the pinned SHA-256" ;;
        13) printf '%s' "the guest's /run/pachinko-studio is not a fresh tmpfs directory" ;;
        14) printf '%s' "the guest kernel has /proc/swaps, so the token on tmpfs could be swapped to disk" ;;
        15) printf '%s' "a hidden path is not empty in the guest" ;;
        16) printf '%s' "the guest has an IPv6 route or address beyond link-local, or its IPv6 tables cannot be read (Open point 11)" ;;
        17) printf '%s' "the guest's instances/ under Studio's data is not empty before its tmpfs" ;;
        18) printf '%s' "the guest's instances/ under Studio's data is not on tmpfs" ;;
        19) printf '%s' "the guest's code graph cache is not bound onto the machine's own disk" ;;
        20) printf '%s' "the guest's git call record could not be rotated" ;;
        21) printf '%s' "a read in the guest failed (the serve log, the loops process or Studio's instance record)" ;;
        *) printf '%s' "a guest command exited $1" ;;
    esac
}

# Passes text from the guest or from curl on, with every token cut out; the text goes
# to sed on standard input, never as an argument.
redact() {
    printf '%s\n' "$1" | /usr/bin/sed -e 's/[0-9a-f]\{64\}/<redacted>/g' -e 's/token=[^[:space:]&]*/token=<redacted>/g' 5<&- 6<&- 7<&-
}

# Every smolvm command, through the launcher; descriptors 5-7 closed for it.
sm() {
    /usr/bin/env -u SHELLOPTS -u BASH_ENV -u ENV -u PS4 /bin/sh "$root/scripts/smolvm.sh" run "$@" </dev/null 5<&- 6<&- 7<&-
}

# guest_run <timeout> <mode> [arguments]: the guest commands, in a fixed environment.
guest_run() {
    g_timeout=$1
    shift
    sm machine exec --name "$N" --timeout "$g_timeout" -- /usr/bin/env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 TERM=dumb /bin/sh -c "$guest" guest "$@"
}

# guest_checks <mode> <timeout>: a check mode, with <digest> <studio sha> <W> <data> and
# each hidden path as the guest sees it.
guest_checks() {
    g_mode=$1
    g_timeout=$2
    set -- "$digest" "$studio_sha" "$root" "$guest_data"
    for x in $hidden; do
        set -- "$@" "$root/$x"
    done
    guest_run "$g_timeout" "$g_mode" "$@"
}

# No ACL entry may allow anything (as scripts/smolvm.sh).
no_allow_acl() {
    acl=$(/bin/ls -lde -- "$1" 5<&- 6<&- 7<&-) || refuse "cannot read the ACL of $1"
    case $acl in
        *' allow '*) refuse "$1 has an ACL entry that allows access beyond its mode bits; remove it (chmod -N $1)" ;;
    esac
}

check_dir() { # check_dir <path> [exact octal mode]
    why=$(h dir "$@" 2>&1) || refuse "$why; it must be a directory of yours that no one else can write"
    no_allow_acl "$1"
}

# holders_of <pids, comma-separated>: sets holders, each as "pid <n> (<command>)".
holders_of() {
    holders=''
    [ -n "$1" ] || return 0
    holders=$({ /bin/ps -o pid=,comm= -p "$1" 2>/dev/null | /usr/bin/sed 's/^ *\([0-9]*\) \(.*\)$/pid \1 (\2)/' | /usr/bin/paste -s -d ',' -; } 5<&- 6<&- 7<&-) || holders=''
    [ -n "$holders" ] || holders="pid $1"
}

unlock() {
    case $1 in
        5) exec 5<&- ;;
        6)
            exec 6<&-
            held6=no
            ;;
        7)
            exec 7<&-
            held7=no
            ;;
    esac
}

# lock <path> <descriptor> <make|exists>: the install locks' protocol (scripts/smolvm.sh):
# the name checked, made if absent (make), opened read-only, locked with lockf at once
# or refused, and the descriptor checked to be the name's file. Returns 1 with lock_why.
lock() {
    l_path=$1
    l_fd=$2
    l_state=$(h lexists "$l_path") || {
        lock_why="cannot check $l_path"
        return 1
    }
    if [ "$l_state" = absent ]; then
        if [ "$3" != make ]; then
            lock_why="$l_path is missing"
            return 1
        fi
        h mklock "$l_path" || {
            lock_why="cannot make $l_path"
            return 1
        }
    fi
    lock_why=$(h file "$l_path" 2>&1) || {
        lock_why="$lock_why; the lock must be a regular file of yours"
        return 1
    }
    l_rc=0
    case $l_fd in
        5)
            exec 5<"$l_path"
            /usr/bin/lockf -s -t 0 5 6<&- 7<&- || l_rc=$?
            ;;
        6)
            exec 6<"$l_path"
            /usr/bin/lockf -s -t 0 6 5<&- 7<&- || l_rc=$?
            ;;
        7)
            exec 7<"$l_path"
            /usr/bin/lockf -s -t 0 7 5<&- 6<&- || l_rc=$?
            ;;
    esac
    if [ "$l_rc" -ne 0 ]; then
        unlock "$l_fd"
        l_pids=$({ "$lsof" -t -- "$l_path" 2>/dev/null | /usr/bin/paste -s -d ',' -; } 5<&- 6<&- 7<&-) || l_pids=''
        holders_of "$l_pids"
        if [ "$l_rc" -eq 75 ]; then
            lock_why="$l_path is held by another process (${holders:-one lsof cannot name}); wait for it to end, or end it, then run again"
        else
            lock_why="cannot lock $l_path (lockf exit $l_rc)"
        fi
        return 1
    fi
    l_rc=0
    case $l_fd in
        5) lock_why=$("$py" -I -B -c "$helper" fd "$l_path" 5 2>&1 6<&- 7<&-) || l_rc=$? ;;
        6) lock_why=$("$py" -I -B -c "$helper" fd "$l_path" 6 2>&1 5<&- 7<&-) || l_rc=$? ;;
        7) lock_why=$("$py" -I -B -c "$helper" fd "$l_path" 7 2>&1 5<&- 6<&-) || l_rc=$? ;;
    esac
    if [ "$l_rc" -ne 0 ]; then
        unlock "$l_fd"
        return 1
    fi
    l_acl=$(/bin/ls -lde -- "$l_path" 5<&- 6<&- 7<&-) || {
        unlock "$l_fd"
        lock_why="cannot read the ACL of $l_path"
        return 1
    }
    case $l_acl in
        *' allow '*)
            unlock "$l_fd"
            lock_why="$l_path has an ACL entry that allows access beyond its mode bits; remove it (chmod -N $l_path)"
            return 1
            ;;
    esac
    case $l_fd in
        6) held6=yes ;;
        7) held7=yes ;;
    esac
}

# smolvm_check <make|exists>: smolvm's stamp, under its install lock (fd 5), released at
# once: the launcher takes that lock itself for every call. status passes exists, so it
# makes no lock entry. Returns 1 with check_why.
smolvm_check() {
    lock "$root/.tools/smolvm.lock" 5 "$1" || {
        check_why=$lock_why
        return 1
    }
    c_rc=0
    /usr/bin/env -u SHELLOPTS -u BASH_ENV -u ENV -u PS4 /bin/sh "$root/scripts/install-smolvm.sh" --check >&2 5<&- 6<&- 7<&- || c_rc=$?
    unlock 5
    [ "$c_rc" -eq 0 ] || {
        check_why="smolvm is not installed as tools/smolvm/smolvm.txt pins it (above)"
        return 1
    }
}

# pop: the first line of rest into popped, and rest loses it.
pop() {
    popped=${rest%%"$nl"*}
    case $rest in
        *"$nl"*) rest=${rest#*"$nl"} ;;
        *) rest='' ;;
    esac
}

# One listing, its entry for N: m_listed (listed or absent), m_state, m_pid, m_port (the
# one mapping of guest port 7000, or -) and m_label. Returns 1 with list_why.
read_machine() {
    listing=$(sm machine ls --json) || {
        list_why="smolvm could not list the machines (above)"
        return 1
    }
    rest=$(printf '%s' "$listing" | h machine "$N" "$guest_port" 2>&1) || {
        list_why="smolvm's listing cannot be read: $rest"
        return 1
    }
    pop
    m_listed=$popped
    m_state='' m_pid='' m_port='' m_label=''
    [ "$m_listed" = listed ] || return 0
    pop
    m_state=$popped
    pop
    m_pid=$popped
    pop
    m_port=$popped
    pop
    m_label=$popped
}

# stop_machine: N stopped, then a listing showing it not running. Returns 1 with stop_why.
stop_machine() {
    sm machine stop --name "$N" >&2 || {
        stop_why="smolvm machine stop --name $N failed (above)"
        return 1
    }
    read_machine || {
        stop_why=$list_why
        return 1
    }
    if [ "$m_listed" = listed ] && [ "$m_state" = running ]; then
        stop_why="after its stop, the listing still shows $N running"
        return 1
    fi
}

# The cleanup of every refusal of up: nothing of this worktree's is left serving. It
# stops N whenever smolvm lists it running, whoever started it; with no state directory
# there is no machine. Any call that fails, for any reason, ends it with "may still be
# serving" and what to run; there is no retry.
cleanup() {
    if [ -z "$state_dir" ]; then
        printf '%s\n' "just studio: this worktree's machine may still be serving: its name could not be formed; run just studio stop" >&2
        exit 1
    fi
    c_state=$(h lexists "$state_dir" 2>/dev/null) || maybe_serving "cannot check $state_dir" "just studio stop"
    [ "$c_state" = present ] || return 0
    if [ "$held6" = no ]; then
        lock "$root/.tools/quint-studio.lock" 6 make || maybe_serving "$lock_why" "just studio stop"
    fi
    unlock 7
    smolvm_check make || maybe_serving "the launcher cannot run: $check_why" "just install-smolvm, then just studio stop"
    read_machine || maybe_serving "$list_why" "just studio stop"
    [ "$m_listed" = listed ] && [ "$m_state" = running ] || return 0
    stop_machine || maybe_serving "$stop_why" "just studio stop"
    say "stopped $N"
}

maybe_serving() {
    printf 'just studio: the machine %s of this worktree may still be serving: %s; run %s\n' "$N" "$1" "$2" >&2
    exit 1
}

# Names from the worktree: home, the state directory and its link, the machine, the data
# directory and the port lock, as decision 0023 forms them.
home=$(h home) || {
    cleaning=yes
    refuse "cannot read your home directory from the user database"
}
names=$(h ident "$root") || {
    cleaning=yes
    refuse "cannot form this worktree's names"
}
base=${names%%"$nl"*}
link_hash=${names#*"$nl"}
cache=$home/Library/Caches/pachinko
state_dir=$cache/smolvm/$base
state_link=/tmp/pachinko-smolvm-$link_hash
N=pachinko-studio-$base
S=$cache/studio/$base
ports_lock=$cache/studio/ports.lock
digest_rec=$state_dir/.pachinko-studio-digest
port_rec=$state_dir/.pachinko-studio-port

# up.1: STUDIO_UI_PORT, when set at all: 1024-65535 and not 7000 (ruling 8, §17 5).
port_var() {
    by_hand=''
    [ -n "${STUDIO_UI_PORT+set}" ] || return 0
    v=$STUDIO_UI_PORT
    case $v in
        '' | *[!0-9]* | 0*) refuse "STUDIO_UI_PORT is '$v', not a decimal port number from 1024 to 65535 (other than 7000); set it to one, or unset it to have a port of $range_first-$range_last searched" ;;
    esac
    if [ "${#v}" -gt 5 ] || [ "$v" -lt 1024 ] || [ "$v" -gt 65535 ] || [ "$v" -eq "$guest_port" ]; then
        refuse "STUDIO_UI_PORT is $v, not a port from 1024 to 65535 other than $guest_port (Studio's own port in the guest); set it to one, or unset it"
    fi
    by_hand=$v
}

# up.2 and up.3: the host and Rosetta.
host_check() {
    h_host="$(/usr/bin/uname -s 5<&- 6<&- 7<&-) $(/usr/bin/uname -m 5<&- 6<&- 7<&-)"
    [ "$h_host" = 'Darwin arm64' ] ||
        refuse "Quint Studio runs in the smolvm machine, on macOS on arm64 only (ruling 4, decision 0023); this host is $h_host"
    [ -e "$rosetta" ] ||
        refuse "Rosetta is not installed ($rosetta is absent); smolvm does not refuse to make an amd64 machine without it (QS01 claim 3), so up refuses first. Install Rosetta (softwareupdate --install-rosetta), then run just studio up again"
}

# up.5: the Quint Studio stamp under fd 6, then the stamped values.
studio_check() {
    /usr/bin/env -u SHELLOPTS -u BASH_ENV -u ENV -u PS4 /bin/sh "$root/scripts/install-quint-studio.sh" --check >&2 5<&- 6<&- 7<&- ||
        refuse "Quint Studio is not installed as tools/quint-studio/studio.txt pins it (above); run just install-quint-studio"
}

stamps() {
    out=$(h stamp "$root/.tools/smolvm/.pachinko-stamp" archive tree 2>&1) ||
        refuse "$out; run just install-smolvm"
    archive=${out%%"$nl"*}
    out=$(h stamp "$root/.tools/quint-studio/.pachinko-stamp" version sha256 2>&1) ||
        refuse "$out; run just install-quint-studio"
    studio_version=${out%%"$nl"*}
    studio_sha=${out#*"$nl"}
}

# up.6: G, the data directory and the layout list, then the budget.
layout_list() {
    G=$(h gitdir "$root" 2>&1) || refuse "$G"
    for p in "$root" "$G" "$S"; do
        case $p in
            *:* | *"$nl"*) refuse "$p holds a colon or a newline, which a smolvm mount (-v host:guest:mode) cannot name" ;;
        esac
    done
    layout="$root:$root:ro"
    count=1
    for x in $writable; do
        layout="$layout$nl$root/$x:$root/$x:rw"
        count=$((count + 1))
    done
    case $G in
        "$root" | "$root"/*) refuse "the common git directory $G lies inside the worktree, where a writable or hidden mount could cover it; run just studio from a worktree whose repository lies outside it" ;;
        *)
            layout="$layout$nl$G:$G:ro"
            count=$((count + 1))
            ;;
    esac
    layout="$layout$nl$S/data:$guest_data:rw"
    count=$((count + 1))
    for x in $hidden; do
        layout="$layout$nl$E:$root/$x:ro"
        count=$((count + 1))
    done
    [ "$count" -le "$budget" ] ||
        refuse "the layout needs $count mounts, over the budget of $budget that QS01 claim 16 found for these network settings (decision 0023); shorten the writable or hidden list, then run just studio up again"
}

# up.7: the layout refusals, made again before every create and start.
layout_checks() {
    why=$(h layout "$root" "$writable $hidden" 2>&1) || refuse "$why"
    why=$(h realdir "$G" 2>&1) || refuse "$why"
    envs=$(h envfiles "$root") || refuse "cannot list $root"
    [ -z "$envs" ] ||
        refuse "the worktree holds $(printf '%s' "$envs" | /usr/bin/tr '\n' ' ' 5<&- 6<&- 7<&-) at its root, which the guest could read and send out (decision 0023); move it out of the worktree, then run just studio up again (one made while Studio runs is readable at once)"
    c_state=$(h lexists "$root/.cache") || refuse "cannot check $root/.cache"
    [ "$c_state" = absent ] ||
        refuse "$root/.cache exists, and the guest could read whatever a tool caches there (decision 0023); move it out of the worktree, then run just studio up again"
    for x in $writable; do
        c_state=$(h lexists "$root/$x") || refuse "cannot check $root/$x"
        [ "$c_state" = absent ] && continue
        why=$(h hardlinks "$root/$x" 2>&1) || refuse "$why"
    done
}

# up.9: the parents of the data directory, then the data directory and its identity.
# $1 is make (up) or check (status, down: nothing is made, an absent one is reported).
studio_parents() {
    check_dir "$home"
    for p in Library Library/Caches Library/Caches/pachinko Library/Caches/pachinko/studio; do
        p_state=$(h lexists "$home/$p") || refuse "cannot check $home/$p"
        if [ "$p_state" = absent ]; then
            if [ "$1" = make ] && [ "$p" = Library/Caches/pachinko/studio ]; then
                /bin/mkdir -m 0700 -- "$home/$p" 5<&- 6<&- 7<&- || refuse "cannot make $home/$p"
            else
                not_made="$home/$p"
                return 1
            fi
        fi
        case $p in
            Library/Caches/pachinko*) check_dir "$home/$p" 0700 ;;
            *) check_dir "$home/$p" ;;
        esac
    done
}

identity_check() {
    why=$(h identity "$S" "$root" "$wt_id" 2>&1) ||
        refuse "$S, Studio's data directory for this worktree's path, cannot be used: $why. Nothing is mounted from it, and it is never adopted without a valid record. If the checkout its record names is gone, delete $S yourself: it holds that checkout's sign-in and every Studio project, and just studio never deletes it. If /bin/ls -la '$S' shows no data/ in it (an up interrupted while making it), nothing is in it to lose: remove it with /bin/rm -rfx -- '$S', then run just studio up again"
}

data_dir() {
    not_made=''
    wt_id=$(h id "$root/.tools/smolvm-state-id" 2>&1) || refuse "$wt_id"
    studio_parents "$1" || return 1
    d_state=$(h lexists "$S") || refuse "cannot check $S"
    if [ "$d_state" = absent ]; then
        if [ "$1" != make ]; then
            not_made=$S
            return 1
        fi
        /bin/mkdir -m 0700 -- "$S" 5<&- 6<&- 7<&- || refuse "cannot make $S"
        h write-new "$S/identity" "path=$root${nl}id=$wt_id$nl" || refuse "cannot write $S/identity"
        /bin/mkdir -m 0700 -- "$S/data" 5<&- 6<&- 7<&- || refuse "cannot make $S/data"
        say "made Studio's data directory $S"
    fi
    identity_check
    s_devino=$(h devino "$S") || refuse "cannot read the device and inode of $S"
    d_devino=$(h devino "$S/data") || refuse "cannot read the device and inode of $S/data"
    why=$(h one-fs "$S" 2>&1) || refuse "$why"
    # The one-link rule covers S/data too, the guest writing there (plan §16 N: step 8 found
    # Studio makes no hard link). Up alone: status and down never refuse on it.
    if [ "$1" = make ]; then
        why=$(h hardlinks "$S/data" 2>&1) || refuse "$why"
    fi
    why=$(h instances "$S/data/instances" 2>&1) ||
        refuse "$why. A stale instance record holds a token, so up refuses it (decision 0023). Recovery: just studio stop; look at the names alone, /bin/ls -la '$S/data/instances' (a token there is of a stopped serve, so dead, and a hit is worth reporting); then /bin/rm -rfx -- '$S/data/instances', which keeps the sign-in; then just studio up"
}

# The identity, the device and inode of S and S/data, and S on one filesystem, again.
data_recheck() {
    identity_check
    now=$(h devino "$S") || refuse "cannot read the device and inode of $S"
    [ "$now" = "$s_devino" ] || refuse "$S was replaced since up checked it (its device and inode differ); run just studio up again"
    now=$(h devino "$S/data") || refuse "cannot read the device and inode of $S/data"
    [ "$now" = "$d_devino" ] || refuse "$S/data was replaced since up checked it (its device and inode differ); run just studio up again"
    why=$(h one-fs "$S" 2>&1) || refuse "$why"
    why=$(h hardlinks "$S/data" 2>&1) || refuse "$why"
}

# up.10: the mount points, each absent directory made with mode 0755, parent first; and
# the empty directory E, made 0755 then 0555, which must be 0555 and empty. With check,
# nothing is made and an absent one is reported.
make_chain() {
    mc_rest=$1
    mc_path=$root
    while [ -n "$mc_rest" ]; do
        mc_part=${mc_rest%%/*}
        case $mc_rest in
            */*) mc_rest=${mc_rest#*/} ;;
            *) mc_rest='' ;;
        esac
        mc_path=$mc_path/$mc_part
        mc_state=$(h lexists "$mc_path") || refuse "cannot check $mc_path"
        [ "$mc_state" = absent ] || continue
        if [ "$2" != make ]; then
            not_made=$mc_path
            return 1
        fi
        /bin/mkdir -m 0755 -- "$mc_path" 5<&- 6<&- 7<&- || refuse "cannot make $mc_path"
    done
}

mount_points() {
    not_made=''
    for x in $writable $hidden; do
        make_chain "$x" "$1" || return 1
    done
    e_state=$(h lexists "$E") || refuse "cannot check $E"
    if [ "$e_state" = absent ]; then
        if [ "$1" != make ]; then
            not_made=$E
            return 1
        fi
        /bin/mkdir -m 0755 -- "$E" 5<&- 6<&- 7<&- || refuse "cannot make $E"
        # No -- after the mode: macOS /bin/chmod takes it for a file. $E is absolute.
        /bin/chmod 0555 "$E" 5<&- 6<&- 7<&- || refuse "cannot set the mode of $E"
    fi
    points_check
}

points_check() {
    why=$(h layout "$root" "$writable $hidden" 2>&1) || refuse "$why"
    for x in $writable; do
        check_dir "$root/$x"
    done
    why=$(h dir "$E" 0555 2>&1) || refuse "$why; $E, mounted over every hidden path, must be an empty directory of yours with mode 0555"
    why=$(h empty "$E" 2>&1) || refuse "$why; $E is mounted over every hidden path and must stay empty: move what is in it out"
}

# up.11: the Smolfile against the approved settings, the other inputs' hashes, and the
# digest of the canonical text.
inputs_digest() {
    smolfile_sha=$(h smolfile "$smolfile" "$approved" 2>&1) || refuse "$smolfile_sha"
    provision_sha=$(h sha "$root/tools/quint-studio/provision.sh" 2>&1) || refuse "$provision_sha"
    wrapper_sha=$(h sha "$root/tools/quint-studio/git-wrapper.sh" 2>&1) || refuse "$wrapper_sha"
    snapshot_sha=$(h sha "$root/tools/quint-studio/snapshot.txt" 2>&1) || refuse "$snapshot_sha"
    ts=$(/usr/bin/sed -n 's/^timestamp=//p' "$root/tools/quint-studio/snapshot.txt" 5<&- 6<&- 7<&-) ||
        refuse "cannot read tools/quint-studio/snapshot.txt"
    case $ts in
        [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]T[0-9][0-9][0-9][0-9][0-9][0-9]Z) ;;
        *) refuse "tools/quint-studio/snapshot.txt does not hold one timestamp=YYYYMMDDTHHMMSSZ line" ;;
    esac
    d_text="smolvm-archive=$archive${nl}studio-sha256=$studio_sha${nl}studio-version=$studio_version${nl}smolfile=$smolfile_sha${nl}provision=$provision_sha${nl}wrapper=$wrapper_sha${nl}snapshot=$snapshot_sha${nl}machine=$N"
    rest=$layout
    while [ -n "$rest" ]; do
        pop
        d_text="$d_text${nl}mount=$popped"
    done
    d_text="$d_text${nl}writable=$writable${nl}hidden=$hidden${nl}data=$S/data${nl}publish=127.0.0.1,[::1]${nl}port-by-hand=${by_hand:-none}$nl"
    digest=$(h digest "$d_text") || refuse "cannot compute the digest"
}

# attest <port>: the listing just read against what up computed (§3 attest).
attest() {
    why=$(printf '%s' "$listing" | h attest "$N" "$approved" "$1" "$digest" "$layout" "$guest_port" 2>&1) || {
        attest_why=$why
        return 1
    }
}

# The digest record: rec_state (absent, valid or invalid), rec_digest, rec_served.
read_digest_record() {
    rest=$(h record "$digest_rec" digest machine served 2>&1) || {
        rec_state=invalid
        rec_why=$rest
        return 0
    }
    pop
    rec_state=$popped
    [ "$rec_state" = present ] || return 0
    pop
    rec_digest=$popped
    pop
    rec_machine=$popped
    pop
    rec_served=$popped
    rec_state=valid
    case $rec_served in
        yes | no) ;;
        *)
            rec_state=invalid
            rec_why="$digest_rec holds served=$rec_served"
            ;;
    esac
}

# The port record against the mapping: 0 when it agrees, 1 with port_rec_why.
port_record_check() {
    rest=$(h record "$port_rec" port machine 2>&1) || {
        port_rec_why=$rest
        return 1
    }
    pop
    if [ "$popped" = absent ]; then
        port_rec_why="there is no port record $port_rec"
        return 1
    fi
    pop
    pr_port=$popped
    pop
    pr_machine=$popped
    [ "$pr_machine" = "$N" ] || {
        port_rec_why="$port_rec names machine=$pr_machine, not $N"
        return 1
    }
    [ "$pr_port" = "$m_port" ] || {
        port_rec_why="$port_rec says port=$pr_port, but $N is mapped to $m_port"
        return 1
    }
}

# The range rule of a recorded or mapped port (B17).
range_ok() {
    case $1 in
        '' | *[!0-9]*) return 1 ;;
    esac
    [ "${#1}" -le 5 ] && [ "$1" -ge 1024 ] && [ "$1" -le 65535 ] && [ "$1" -ne "$guest_port" ] || return 1
    if [ "$1" -ge "$range_first" ] && [ "$1" -le "$range_last" ]; then
        return 0
    fi
    [ "$1" = "$by_hand" ]
}

# The record matrix of a stopped machine (up.14, status): 0, or 1 with matrix_why.
record_matrix() {
    if [ "$rec_served" = yes ]; then
        port_record_check || {
            matrix_why=$port_rec_why
            return 1
        }
    else
        p_state=$(h lexists "$port_rec") || {
            matrix_why="cannot check $port_rec"
            return 1
        }
        if [ "$p_state" = present ]; then
            port_record_check || {
                matrix_why=$port_rec_why
                return 1
            }
        fi
    fi
    range_ok "$m_port" || {
        matrix_why="$N is mapped to port $m_port, which is not in $range_first-$range_last, not the STUDIO_UI_PORT its digest names, or is $guest_port"
        return 1
    }
}

# own_read <port> <pid>: the full listener predicate; own_class ok, collision (own_why
# the pids), check or lsof. Every foreign pid seen is kept in seen_foreign.
own_read() {
    own_class=ok
    own_why=''
    o_rc=0
    o_out=$(h own "$lsof" "$1" "$2" 2>&1) || o_rc=$?
    case $o_rc in
        0) return 0 ;;
        1)
            own_class=${o_out%% *}
            own_why=${o_out#* }
            ;;
        *)
            own_class=lsof
            own_why=$o_out
            ;;
    esac
    case $own_class in
        collision) seen_foreign=${seen_foreign:+$seen_foreign,}$own_why ;;
        check) ;;
        *) own_class=lsof ;;
    esac
    return 1
}

# curl_code <url>: one request, the URL on standard input; sets c_rc and c_res (the code,
# a space, the redirect, and anything curl said on standard error).
curl_code() {
    c_rc=0
    c_res=$(printf 'url = "%s"\n' "$1" | /usr/bin/curl -q -K - --noproxy '*' -sS --max-time 2 -o /dev/null -w '%{http_code} %{redirect_url}' 2>&1 5<&- 6<&- 7<&-) || c_rc=$?
}

# foreign_of <pids, comma-separated> <pid of N>: every other pid joins seen_foreign.
foreign_of() {
    old_ifs=$IFS
    IFS=,
    for q in $1; do
        [ "$q" = "$2" ] || seen_foreign=${seen_foreign:+$seen_foreign,}$q
    done
    IFS=$old_ifs
}

# c_fail <class> <why>: a failure of confirm; a fresh port read first, in which another
# pid, or any seen earlier in this run on the port, makes it a collision.
c_fail() {
    c_class=$1
    c_why=$2
    if [ -n "$c_port" ]; then
        f_rc=0
        f_out=$(h holders "$lsof" "$c_port" 2>&1) || f_rc=$?
        if [ "$f_rc" -ne 0 ]; then
            [ -n "$seen_foreign" ] || {
                c_class=lsof
                c_why="$c_why; then the port read failed: $f_out"
            }
        else
            foreign_of "$f_out" "$m_pid"
        fi
    fi
    if [ -n "$seen_foreign" ]; then
        c_class=collision
        c_why=$seen_foreign
    fi
    return 1
}

# confirm <port of this run, or record>: classifies a running N and changes nothing
# (§3 up.20, round 2 order). c_class is ok, collision, mismatch, dead, lsof or check, with
# c_why; on ok, tok holds the token and c_port the port.
confirm() {
    c_class=ok
    c_why=''
    c_port=''
    tok=''
    # (i) one listing, N running, every attested key.
    read_machine || {
        c_fail check "$list_why"
        return 1
    }
    [ "$m_listed" = listed ] && [ "$m_state" = running ] && [ "$m_pid" != - ] || {
        c_fail check "the listing shows $N ${m_state:-absent}, not running with a pid"
        return 1
    }
    case $m_port in
        '' | *[!0-9]*)
            c_fail mismatch "$N has no single mapping of guest port $guest_port"
            return 1
            ;;
    esac
    c_port=$m_port
    attest "$m_port" || {
        c_fail check "attest: $attest_why"
        return 1
    }
    # (ii) the port: this run's, or the port record and the range rule.
    if [ "$1" = record ]; then
        port_record_check || {
            c_fail mismatch "$port_rec_why"
            return 1
        }
        range_ok "$m_port" || {
            c_fail mismatch "$N is mapped to port $m_port, outside the range rule"
            return 1
        }
    else
        [ "$m_port" = "$1" ] || {
            c_fail mismatch "$N is mapped to port $m_port, not $1"
            return 1
        }
    fi
    # (iii-a) the guest re-check; (iii-b) the token, here and nowhere else.
    g_rc=0
    guest_checks recheck 60s >&2 || g_rc=$?
    [ "$g_rc" -eq 0 ] || {
        c_fail check "$(guest_why "$g_rc")"
        return 1
    }
    g_rc=0
    tok=$(guest_run 30s token) || g_rc=$?
    case $tok in
        *[!0-9a-f]*) g_rc=1 ;;
    esac
    [ "$g_rc" -eq 0 ] && [ "${#tok}" -eq 64 ] || {
        tok=''
        c_fail check "the guest's serve log holds no single token line"
        return 1
    }
    # (vi-1) every listener on the port N's, on the two loopback addresses.
    own_read "$m_port" "$m_pid" || {
        tok=''
        c_class=$own_class
        c_why=$own_why
        [ -z "$seen_foreign" ] || {
            c_class=collision
            c_why=$seen_foreign
        }
        return 1
    }
    # (iv) 401 without the token, 200 with it.
    curl_code "http://127.0.0.1:$m_port/"
    bare_ok=no
    if [ "$c_rc" -eq 0 ] && [ "$c_res" = '401 ' ]; then
        bare_ok=yes
        curl_code "http://127.0.0.1:$m_port/?token=$tok"
    fi
    if [ "$bare_ok" = no ] || [ "$c_rc" -ne 0 ] || [ "$c_res" != '200 ' ]; then
        c_said=$(redact "$c_res")
        tok=''
        if own_read "$m_port" "$m_pid"; then
            c_class=dead
            c_why="Studio does not answer on port $m_port as it should (curl exit $c_rc: $c_said)"
        else
            c_class=$own_class
            c_why=$own_why
        fi
        [ -z "$seen_foreign" ] || {
            c_class=collision
            c_why=$seen_foreign
        }
        return 1
    fi
    # (v) Studio's instance record on the tmpfs, and its data root.
    g_rc=0
    guest_checks environ 30s >&2 || g_rc=$?
    [ "$g_rc" -eq 0 ] || {
        tok=''
        c_fail check "$(guest_why "$g_rc")"
        return 1
    }
    # (vi-2) the same port read again.
    own_read "$m_port" "$m_pid" || {
        tok=''
        c_class=$own_class
        c_why=$own_why
        [ -z "$seen_foreign" ] || {
            c_class=collision
            c_why=$seen_foreign
        }
        return 1
    }
}

# The machine with another digest, or none: refused until down and up (up.12). Returns 1
# with digest_why.
digest_matches() {
    read_digest_record
    case $rec_state in
        absent) digest_why="there is no digest record $digest_rec" ;;
        invalid) digest_why=$rec_why ;;
        *)
            if [ "$rec_digest" != "$digest" ] || [ "$rec_machine" != "$N" ]; then
                digest_why="$digest_rec records another digest or machine"
            elif [ "$m_label" != "$digest" ]; then
                digest_why="the label pachinko-studio-digest of $N is missing or differs"
            else
                return 0
            fi
            ;;
    esac
    return 1
}

# The collision procedure (§3): collide <phase> <made: yes|no> [why N failed]. A fresh
# port read; with another process on the port (now or earlier in this run), N is
# stopped and, if made in this run, deleted with its records; then a hand-set port is
# refused, a searched one searched again (retry=yes), and an existing machine refused.
# With none, the failure is N's own. Each launcher call is checked; none is retried.
collide() {
    f_rc=0
    f_out=$(h holders "$lsof" "$port" 2>&1) || f_rc=$?
    [ "$f_rc" -eq 0 ] || refuse "lsof: $f_out; up cannot tell whether another process holds port $port, so it stops here"
    foreign_of "$f_out" "${m_pid:-}"
    if [ -n "$seen_foreign" ]; then
        holders_of "$seen_foreign"
        say "port $port is held by another process ($holders): a collision at $1, not a failure of $N"
        sm machine stop --name "$N" >&2 || refuse "smolvm machine stop --name $N failed (above); $N may still be serving or mapped to port $port; run just studio down"
        read_machine || refuse "$list_why; $N may still be serving or mapped to port $port; run just studio down"
        [ "$m_listed" = listed ] && [ "$m_state" != running ] ||
            refuse "the listing does not show $N stopped; it may still be serving or mapped to port $port; run just studio down"
        if [ "$2" = yes ]; then
            sm machine delete -f --name "$N" >&2 || refuse "smolvm machine delete -f --name $N failed (above); $N may still be mapped to port $port; run just studio down"
            read_machine || refuse "$list_why; $N may still be mapped to port $port; run just studio down"
            [ "$m_listed" = absent ] || refuse "the listing still shows $N after its delete; run just studio down"
            why=$(h remove "$digest_rec" "$port_rec" 2>&1) || refuse "$why; run just studio down"
        fi
        if [ -n "$by_hand" ]; then
            refuse "STUDIO_UI_PORT=$port is held by $holders; free it, or set STUDIO_UI_PORT to another port"
        fi
        if [ "$2" = yes ]; then
            seen_foreign=''
            search_from=$((port + 1))
            retry=yes
            return 0
        fi
        refuse "port $port, recorded for $N, is held by $holders; up never moves a machine to another port: end that process, or run just studio down, then just studio up"
    fi
    case $1 in
        start) refuse "$N did not start as it should (${3:-smolvm machine start failed, above}), and lsof shows no other process holding port $port; run just studio down, then just studio up. lsof runs as you, so it cannot see a listener of root or another user, which may hold the port (smolvm then says Address already in use): end that listener, or run just studio down, then set STUDIO_UI_PORT to another port and run just studio up" ;;
        wait)
            t_out=$(guest_run 30s tail 2>&1) || :
            refuse "Studio did not answer on port $port within $wait_limit seconds; the last lines of its log (redacted):$nl$(redact "$t_out")${nl}run just studio down, then just studio up"
            ;;
        *) refuse "$N failed its confirmation at port $port: $c_why; run just studio down" ;;
    esac
}

# Before every create and start: the layout, the empty directory and the data directory.
prestart_checks() {
    layout_checks
    points_check
    data_recheck
}

# A start, the post-start listener check and the phase marker; collide on a failure.
start_machine() {
    prestart_checks
    s_rc=0
    sm machine start --name "$N" >&2 || s_rc=$?
    if [ "$s_rc" -ne 0 ]; then
        m_pid=''
        collide start "$1"
        return 0
    fi
    read_machine || refuse "$list_why"
    [ "$m_listed" = listed ] && [ "$m_state" = running ] && [ "$m_pid" != - ] || {
        m_pid=''
        collide start "$1" "the listing does not show it running with a pid"
        return 0
    }
    data_recheck
    own_read "$port" "$m_pid" || {
        [ "$own_class" != lsof ] || refuse "lsof: $own_why"
        collide start "$1" "$own_why"
        return 0
    }
    say "port $port held by $N"
    unlock 7
}

# up.13: a new machine on a searched or hand-set port, under the port lock.
new_machine() {
    [ "$held7" = no ] || unlock 7
    lock "$ports_lock" 7 make || refuse "$lock_why"
    why=$(h remove "$digest_rec" "$digest_rec.new" "$port_rec" "$port_rec.new" 2>&1) || refuse "$why"
    if [ -n "$by_hand" ]; then
        f_rc=0
        f_out=$(h free "$lsof" "$by_hand" 2>&1) || f_rc=$?
        case $f_rc in
            0) port=$by_hand ;;
            1)
                holders_of "$f_out"
                refuse "STUDIO_UI_PORT=$by_hand is taken by $holders; free it, or set STUDIO_UI_PORT to another port"
                ;;
            *) refuse "lsof: $f_out; up cannot tell which ports are free, so it stops here" ;;
        esac
    else
        candidates=''
        p=$search_from
        while [ "$p" -le "$range_last" ]; do
            candidates="$candidates $p"
            p=$((p + 1))
        done
        [ -n "$candidates" ] || refuse "no port of $range_first-$range_last is left to try; free one, or set STUDIO_UI_PORT"
        f_rc=0
        f_out=$(h free "$lsof" "$candidates" 2>&1) || f_rc=$?
        case $f_rc in
            0) port=$f_out ;;
            1) refuse "every port of $search_from-$range_last has a listener; free one, or set STUDIO_UI_PORT" ;;
            *) refuse "lsof: $f_out; up cannot tell which ports are free, so it stops here" ;;
        esac
    fi
    prestart_checks
    set -- machine create --name "$N" --smolfile "$smolfile"
    rest=$layout
    while [ -n "$rest" ]; do
        pop
        set -- "$@" -v "$popped"
    done
    set -- "$@" -p "$port:$guest_port" --label "pachinko-studio-digest=$digest"
    say "creating $N on port $port"
    sm "$@" >&2 || refuse "smolvm could not create $N (above)"
    again=$(h smolfile "$smolfile" "$approved" 2>&1) || again=''
    if [ "$again" != "$smolfile_sha" ]; then
        sm machine delete -f --name "$N" >&2 || refuse "$smolfile changed while $N was created, and its delete failed (above); run just studio down"
        refuse "$smolfile changed while $N was created, so $N was deleted; run just studio up again"
    fi
    h write-new "$digest_rec" "digest=$digest${nl}machine=$N${nl}served=no$nl" || refuse "cannot write $digest_rec"
    read_machine || refuse "$list_why"
    [ "$m_listed" = listed ] || refuse "the listing does not show $N after its create"
    attest "$port" || refuse "attest: $attest_why; run just studio down, then just studio up"
    m_pid=''
    start_machine yes
}

# up.14: a stopped machine on its recorded port, under the port lock.
stopped_machine() {
    lock "$ports_lock" 7 make || refuse "$lock_why"
    read_machine || refuse "$list_why"
    [ "$m_listed" = listed ] && [ "$m_state" != running ] || refuse "the listing no longer shows $N stopped; run just studio up again"
    record_matrix || refuse "$matrix_why; run just studio down, then just studio up"
    port=$m_port
    attest "$port" || refuse "attest: $attest_why; run just studio down, then just studio up"
    prestart_checks
    f_rc=0
    f_out=$(h free "$lsof" "$port" 2>&1) || f_rc=$?
    case $f_rc in
        0) ;;
        1)
            holders_of "$f_out"
            refuse "port $port, recorded for $N, is taken by $holders; up never moves a machine to another port: end that process, or run just studio down, then just studio up"
            ;;
        *) refuse "lsof: $f_out; up cannot tell whether port $port is free, so it stops here" ;;
    esac
    m_pid=''
    start_machine no
}

# up.15: provisioning, once, on a machine made in this run.
provision() {
    say "provisioning $N: packages from the snapshot $ts, the git wrapper, the extraction (minutes)"
    p_rc=0
    p_out=$(guest_run 30m provision "$root" "$G" "$ts" "$studio_sha" "$wrapper_sha" "$provision_sha" "$digest" 2>&1) || p_rc=$?
    [ "$p_rc" -eq 0 ] ||
        refuse "provisioning $N failed (exit $p_rc); the end of its log, redacted:$nl$(redact "$p_out")${nl}the machine is kept, stopped, for its log; run just studio down, then just studio up"
}

# up.16 to up.21 on a running machine of this run's port; retry=yes after a collision on
# a searched port.
serve_machine() {
    read_machine || refuse "$list_why"
    attest "$port" || refuse "attest: $attest_why; run just studio down, then just studio up"
    g_rc=0
    guest_checks prepare 60s >&2 || g_rc=$?
    [ "$g_rc" -eq 0 ] || refuse "$(guest_why "$g_rc"); run just studio down, then just studio up"
    set -- "$digest" "$studio_sha" "$root" "$guest_data"
    for x in $hidden; do
        set -- "$@" "$root/$x"
    done
    sm machine exec -d --name "$N" -- /usr/bin/env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 TERM=dumb OWD="$root" CBM_CACHE_DIR=/root/.pachinko-studio/codebase-memory /bin/sh -c "$guest" guest serve "$@" >&2 ||
        refuse "smolvm could not start serve in $N (above); run just studio down, then just studio up"
    # up.18: wait for the UI.
    w_start=$(/bin/date +%s 5<&- 6<&- 7<&-)
    while :; do
        curl_code "http://127.0.0.1:$port/"
        if [ "$c_rc" -eq 0 ] && [ "$c_res" = '401 ' ]; then
            break
        fi
        w_now=$(/bin/date +%s 5<&- 6<&- 7<&-)
        if [ $((w_now - w_start)) -ge "$wait_limit" ]; then
            collide wait "$made"
            return 0
        fi
        /bin/sleep 0.5 5<&- 6<&- 7<&-
    done
    # up.19 and up.20: the token and the confirmation.
    if ! confirm "$port"; then
        if [ "$c_class" = collision ]; then
            collide confirmation "$made"
            return 0
        fi
        refuse "$N failed its confirmation ($c_class): $c_why; run just studio down, then just studio up"
    fi
    # up.21: the port record, then served=yes; one more port read; then the lines.
    h write-replace "$port_rec" "port=$port${nl}machine=$N$nl" || refuse "cannot write $port_rec"
    h write-replace "$digest_rec" "digest=$digest${nl}machine=$N${nl}served=yes$nl" || refuse "cannot write $digest_rec"
    read_machine || {
        tok=''
        refuse "$list_why"
    }
    [ "$m_listed" = listed ] && [ "$m_state" = running ] && [ "$m_pid" != - ] || {
        tok=''
        refuse "the listing does not show $N running after its confirmation"
    }
    own_read "$port" "$m_pid" || {
        tok=''
        if [ "$own_class" = collision ]; then
            collide confirmation "$made"
            return 0
        fi
        refuse "$own_why"
    }
    printf 'just studio: open http://127.0.0.1:%s/?token=%s\n' "$port" "$tok"
    tok=''
    printf 'just studio: port %s\n' "$port"
    exit 0
}

up_main() {
    port_var
    host_check
    # up.4: .tools, then the Studio install lock.
    why=$(h realdir "$root/.tools" 2>&1) ||
        refuse "$why; .tools must be this worktree's own directory: run just install-smolvm, then just install-quint-studio"
    lock "$root/.tools/quint-studio.lock" 6 make || refuse "$lock_why"
    # up.5: both stamps.
    smolvm_check make || refuse "$check_why; run just install-smolvm"
    studio_check
    stamps
    # up.6 and up.7.
    layout_list
    layout_checks
    # up.8: the first launcher call, which makes QS02's state on a fresh worktree.
    read_machine || refuse "$list_why"
    # up.9, up.10, up.11.
    data_dir make || refuse "$not_made is missing; the launcher makes it, so run just studio up again"
    executables=$(h executables "$S/data" 2>&1) || refuse "$executables"
    rest=$executables
    while [ -n "$rest" ]; do
        pop
        say "executable in Studio's data: $popped"
    done
    mount_points make || refuse "cannot make $not_made"
    inputs_digest
    # up.12: the existing machine, if any.
    made=no
    search_from=$range_first
    seen_foreign=''
    path=new
    read_machine || refuse "$list_why"
    if [ "$m_listed" = listed ]; then
        digest_matches || refuse "$N was made from other inputs than this up's ($digest_why); run just studio down, then just studio up, which rebuilds it and keeps Studio's data"
        case $m_state in
            running)
                if confirm record; then
                    printf 'just studio: open http://127.0.0.1:%s/?token=%s\n' "$c_port" "$tok"
                    tok=''
                    printf 'just studio: port %s\n' "$c_port"
                    exit 0
                fi
                case $c_class in
                    collision)
                        holders_of "$c_why"
                        refuse "port $c_port, recorded for $N, is held by $holders; up never moves a machine to another port: end that process, or run just studio down, then just studio up"
                        ;;
                    dead)
                        say "$N runs, but $c_why; stopping it to start it again"
                        stop_machine || refuse "$stop_why"
                        ;;
                    lsof) refuse "lsof: $c_why; up cannot tell who holds the port, so it stops here" ;;
                    *) refuse "$N runs but fails its confirmation ($c_class): $c_why; run just studio down, then just studio up" ;;
                esac
                ;;
        esac
        path=stopped
    fi
    while :; do
        retry=no
        if [ "$path" = new ]; then
            made=yes
            new_machine
            [ "$retry" = no ] || continue
            provision
        else
            stopped_machine
        fi
        serve_machine
        [ "$retry" = no ] || path=new
    done
}

status_main() {
    port_var
    lock "$root/.tools/quint-studio.lock" 6 exists || refuse "$lock_why; run just install-quint-studio"
    smolvm_check exists || refuse "$check_why; run just install-smolvm"
    studio_check
    s_state=$(h lexists "$state_dir") || refuse "cannot check $state_dir"
    if [ "$s_state" = absent ]; then
        printf '%s\n' 'just studio: no machine for this worktree'
        exit 0
    fi
    why=$(h realdir "$state_dir" 2>&1) || refuse "$why"
    for sub in tmp docker-config; do
        h realdir "$state_dir/$sub" >/dev/null 2>&1 ||
            refuse "QS02's state is incomplete ($state_dir/$sub is not a directory of yours; after a restart its link is gone); just studio up makes it again"
    done
    h link "$state_link" "$state_dir" >/dev/null 2>&1 ||
        refuse "QS02's state is incomplete ($state_link is not the link to $state_dir; after a restart it is gone); just studio up makes it again"
    # The launcher makes an absent state lock; status makes nothing, so it refuses first.
    l_state=$(h lexists "$state_dir.lock") || refuse "cannot check $state_dir.lock"
    [ "$l_state" = present ] || refuse "QS02's state lock $state_dir.lock is missing; just studio up makes it again"
    read_machine || refuse "$list_why"
    if [ "$m_listed" = absent ]; then
        printf '%s\n' 'just studio: no machine for this worktree'
        exit 0
    fi
    # The machine line first, from smolvm's own listing, so a refusal below still says
    # whether the machine runs.
    if [ "$m_state" = running ]; then
        printf 'just studio: machine %s running\n' "$N"
    else
        printf 'just studio: machine %s stopped\n' "$N"
    fi
    # A machine is listed: what confirm needs, from up.2-up.11 run check-only.
    host_check
    stamps
    layout_list
    layout_checks
    data_dir check || refuse "$not_made is not made yet: just studio up makes it"
    mount_points check || refuse "$not_made is not made yet: just studio up makes it"
    inputs_digest
    seen_foreign=''
    digest_matches || refuse "$N was made from other inputs than these ($digest_why); run just studio down, then just studio up"
    if [ "$m_state" != running ]; then
        record_matrix || refuse "$matrix_why"
        printf 'just studio: Quint Studio %s pinned; extraction stamp not read (stopped)\n' "$studio_version"
        exit 0
    fi
    if ! confirm record; then
        [ "$c_class" != collision ] || {
            holders_of "$c_why"
            c_why="another process holds the port: $holders"
        }
        refuse "$N runs but fails its confirmation ($c_class): $c_why"
    fi
    printf 'just studio: Quint Studio %s pinned; extraction stamp matches\n' "$studio_version"
    printf 'just studio: open http://127.0.0.1:%s/?token=%s\n' "$c_port" "$tok"
    tok=''
    printf 'just studio: port %s\n' "$c_port"
    printf 'just studio: publisher pid %s\n' "$m_pid"
    exit 0
}

# mcp's refusals: each is the whole of standard error, one line, exit 1.
r1="Quint Studio's MCP server needs this worktree's machine, and there is none or its state is incomplete; run just studio up"
r3="Quint Studio's serve is not running in $N as just studio up starts it, so its MCP server cannot answer; run just studio up"
r7="a check of this worktree's machine failed, so Quint Studio's MCP server was not started; just studio status names it, then run just studio up"
sentinel='smolvm launcher: running the stamped smolvm'

# mcp_no <code> <line>: the check phase's mapped refusal, written last, then its code: 20
# R1, 21 R2, 22 R3, 23 R4, 24 R5; 27 a launcher call that failed (its own refusal, if
# any, is in the log).
mcp_no() {
    printf '\njust studio: refused: %s\n' "$2"
    exit "$1"
}

# The check phase, run in a subshell with both streams captured and standard input from
# /dev/null: status's checks for a running machine, with no token read. A failure through
# refuse or set -e exits 1, mapped to R7.
mcp_checks() {
    # The state, as status checks it, before any launcher call: the launcher would make it.
    s_state=$(h lexists "$state_dir") || exit 1
    [ "$s_state" = present ] || mcp_no 20 "$r1"
    why=$(h realdir "$state_dir" 2>&1) || refuse "$why"
    for sub in tmp docker-config; do
        h realdir "$state_dir/$sub" >/dev/null 2>&1 || mcp_no 20 "$r1"
    done
    h link "$state_link" "$state_dir" >/dev/null 2>&1 || mcp_no 20 "$r1"
    l_state=$(h lexists "$state_dir.lock") || exit 1
    [ "$l_state" = present ] || mcp_no 20 "$r1"
    port_var
    host_check
    l_rc=0
    if ! smolvm_check exists; then
        [ "$l_rc" -ne 75 ] || mcp_no 24 "Quint Studio's MCP server cannot start while another process holds this worktree's lock: $check_why"
        refuse "$check_why"
    fi
    studio_check
    stamps
    read_machine || mcp_no 27 "$list_why"
    [ "$m_listed" = listed ] || mcp_no 20 "$r1"
    [ "$m_state" = running ] ||
        mcp_no 21 "Quint Studio's MCP server needs this worktree's machine running, and smolvm lists $N as $m_state; run just studio up"
    [ "$m_pid" != - ] ||
        mcp_no 21 "Quint Studio's MCP server needs this worktree's machine running, and smolvm lists $N as running with no pid; run just studio up"
    layout_list
    layout_checks
    data_dir check || refuse "$not_made is not made yet"
    mount_points check || refuse "$not_made is not made yet"
    inputs_digest
    digest_matches || mcp_no 23 "$N was made from other inputs than this worktree's ($digest_why); run just studio down, then just studio up"
    attest "$m_port" || refuse "attest: $attest_why"
    for g_mode in recheck environ served; do
        g_rc=0
        guest_checks "$g_mode" 10s || g_rc=$?
        case $g_rc in
            0) ;;
            21)
                [ "$g_mode" != recheck ] || refuse "$(guest_why 21)"
                mcp_no 22 "$r3"
                ;;
            1[0-9] | 20) refuse "$(guest_why "$g_rc")" ;;
            *) mcp_no 27 "the guest check $g_mode exited $g_rc" ;;
        esac
    done
}

mcp_main() {
    # The worktree the session was started for, before any lock or launcher call.
    if [ -z "${CLAUDE_PROJECT_DIR+set}" ]; then
        printf 'just studio: refused: %s\n' "CLAUDE_PROJECT_DIR is not set, so the worktree this MCP server was started for cannot be checked; Claude Code sets it, or set it to $root by hand" >&2
        exit 1
    fi
    p_dir=''
    if [ -n "$CLAUDE_PROJECT_DIR" ]; then
        p_dir=$(CDPATH='' cd -P -- "$CLAUDE_PROJECT_DIR" 2>/dev/null && pwd -P) || p_dir=''
    fi
    if [ -z "$p_dir" ] || [ "$p_dir" != "$root" ]; then
        printf 'just studio: refused: %s\n' "CLAUDE_PROJECT_DIR does not name this worktree, $root, so Quint Studio's MCP server was not started here; start Claude Code in the worktree whose machine it should reach" >&2
        exit 1
    fi
    # The Studio install lock, kept through the exec for the whole session, so no just
    # studio action and no second session acts between these checks and the launcher's
    # own locks. Its standard error goes to /dev/null, so that the shell's diagnostic of a
    # failed open of fd 6 (the lock removed after its check) is not a second line. A trap
    # runs inside that redirection, so for this call the HUP/INT/TERM trap writes its line
    # to fd 3, a copy of the real standard error; lock's short-lived children inherit fd 3,
    # and it is closed once the usual trap is back, before the checks and the exec.
    exec 3>&2
    trap 'printf "%s\n" "just studio: interrupted by a signal" >&3; exit 1' HUP INT TERM
    l_rc=0
    if ! lock "$root/.tools/quint-studio.lock" 6 exists 2>/dev/null; then
        if [ "$l_rc" -eq 75 ]; then
            printf 'just studio: refused: %s\n' "Quint Studio's MCP server cannot start while another process holds this worktree's lock: $lock_why" >&2
        else
            printf 'just studio: refused: %s\n' "$r7" >&2
        fi
        exit 1
    fi
    trap 'refuse "interrupted by a signal"' HUP INT TERM
    exec 3>&-
    set +e
    m_log=$(
        set -e
        mcp_checks </dev/null 2>&1
    )
    m_rc=$?
    set -e
    if [ "$m_rc" -eq 0 ]; then
        exec /usr/bin/env -u SHELLOPTS -u BASH_ENV -u ENV -u PS4 /bin/sh "$root/scripts/smolvm.sh" run machine exec -i --name "$N" -- /usr/bin/env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 OWD="$root" CBM_CACHE_DIR=/root/.pachinko-studio/codebase-memory /opt/quint-studio/squashfs-root/AppRun mcp 5<&- 7<&-
    fi
    line=''
    case $m_rc in
        2[0-4])
            last=${m_log##*"$nl"}
            case $last in
                'just studio: refused: '*) line=$last ;;
            esac
            ;;
        27)
            # The launcher's refusal, which it prints before any sentinel: so only one after
            # the last sentinel belongs to the call that failed.
            after=$m_log
            case $after in
                *"$sentinel"*) after=${after##*"$sentinel"} ;;
            esac
            old_ifs=$IFS
            IFS=$nl
            set -f
            for l in $after; do
                case $l in
                    'smolvm launcher: refused: '*) line=$l ;;
                esac
            done
            set +f
            IFS=$old_ifs
            ;;
    esac
    [ -n "$line" ] || line="just studio: refused: $r7"
    printf '%s\n' "$line" >&2
    exit 1
}

stop_main() {
    lock "$root/.tools/quint-studio.lock" 6 make || refuse "$lock_why"
    s_state=$(h lexists "$state_dir") || refuse "cannot check $state_dir"
    if [ "$s_state" = absent ]; then
        printf '%s\n' 'just studio: no machine for this worktree'
        exit 0
    fi
    read_machine || refuse "$list_why"
    if [ "$m_listed" = absent ]; then
        printf '%s\n' 'just studio: no machine for this worktree'
        exit 0
    fi
    if [ "$m_state" = running ]; then
        stop_machine || refuse "$stop_why; $N may still be serving"
    fi
    printf 'just studio: machine %s stopped\n' "$N"
    exit 0
}

down_main() {
    lock "$root/.tools/quint-studio.lock" 6 make || refuse "$lock_why"
    s_state=$(h lexists "$state_dir") || refuse "cannot check $state_dir"
    if [ "$s_state" = present ]; then
        read_machine || refuse "$list_why"
        if [ "$m_listed" = listed ]; then
            if [ "$m_state" = running ]; then
                stop_machine || refuse "$stop_why; $N may still be serving"
            fi
            sm machine delete -f --name "$N" >&2 || refuse "smolvm machine delete -f --name $N failed (above)"
            read_machine || refuse "$list_why"
            [ "$m_listed" = absent ] || refuse "the listing still shows $N after its delete"
            say "deleted the machine $N"
        else
            say "no machine to delete"
        fi
        why=$(h remove "$digest_rec" "$digest_rec.new" "$port_rec" "$port_rec.new" 2>&1) || refuse "$why"
    else
        say "no machine to delete"
    fi
    say "this worktree's smolvm state stays in $state_dir; just smolvm-purge removes it"
    # The data directory: up.9's parents and identity check, read-only, with its device and
    # inode now.
    not_made=''
    studio_parents check || {
        say "no data directory for this worktree"
        exit 0
    }
    d_state=$(h lexists "$S") || refuse "cannot check $S"
    if [ "$d_state" = absent ]; then
        say "no data directory for this worktree"
        exit 0
    fi
    wt_id=$(h id "$root/.tools/smolvm-state-id" 2>&1) || refuse "$wt_id; the data directory $S is kept"
    identity_check
    why=$(h one-fs "$S" 2>&1) || refuse "$why"
    s_devino=$(h devino "$S") || refuse "cannot read the device and inode of $S"
    d_devino=$(h devino "$S/data") || refuse "cannot read the device and inode of $S/data"
    case $S in
        *"'"*) refuse "$S holds a single quote, so up prints no command for it; delete it by hand to delete Studio's sign-in and projects" ;;
    esac
    say "kept Studio's data directory $S (the sign-in and every project); the line below deletes it, and just studio never runs it. Run it only now, before any later just studio up: up reuses this directory, so the line would then delete the sign-in and projects that up serves"
    q="'"
    d1="${s_devino%%:*} ${s_devino#*:}"
    d2="${d_devino%%:*} ${d_devino#*:}"
    printf '%s\n' "[ \"\$(/usr/bin/stat -f $q%d %i$q $q$S$q)\" = $q$d1$q ] && [ \"\$(/usr/bin/stat -f $q%d %i$q $q$S/data$q)\" = $q$d2$q ] && /usr/bin/find -x $q$S$q -type d -exec /bin/chmod u+rwx {} + && /bin/rm -rfx -- $q$S$q"
    exit 0
}

case $action in
    up) up_main ;;
    status) status_main ;;
    stop) stop_main ;;
    down) down_main ;;
    mcp) mcp_main ;;
esac
