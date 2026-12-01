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
        /usr/bin/printf '%s\n' 'install-quint-studio: refused: the environment exports a shell function (BASH_FUNC_...), which /bin/sh would run in place of a command of this script; unset it, then run again' >&2
        exit 1
        ;;
    *)
        /usr/bin/printf '%s\n' 'install-quint-studio: refused: cannot read the environment to check it for an exported shell function' >&2
        exit 1
        ;;
esac
# Quint Studio's Linux AppImage, which runs in the smolvm machine (decision 0022),
# downloaded from the stable/latest URL tools/quint-studio/studio.txt pins and
# installed into .tools/quint-studio/ only if its SHA-256 is the pinned one.
# macOS on arm64 only. Two modes:
#
# - No argument (`just install-quint-studio`): install. It refuses another host,
#   a pin that fails scripts/check-quint-studio-pin.sh, a symlink or
#   non-directory at .tools or .tools/quint-studio, and a symlink or non-regular
#   file at .tools/quint-studio/quint-studio.AppImage or at its stamp,
#   .tools/quint-studio/.pachinko-stamp; each test is made without following a
#   link. It takes the install lock (below), then skips, with no network, only
#   when the skip test passes. Any other tree is replaced: the AppImage is
#   downloaded into a fresh .tools/install-quint-studio.* directory, hashed
#   there, and on a match made mode 0555 and stamped beside it; only then is the
#   old tree moved aside into the temporary directory and the new one moved into
#   place, and the skip test run again. On a mismatch it prints both hashes, the
#   final URL the download reached, the version that URL names and where the
#   re-pin procedure is, and installs nothing. The only path ever removed is
#   the temporary directory.
# - `--check` (for QS04's `just studio`): offline and read-only. The same
#   refusals, then the skip test; exit 0 only when it passes, else exit 1 naming
#   just install-quint-studio. It writes nothing and takes no lock. A caller
#   runs it as the recipes run this script, `/usr/bin/env -u SHELLOPTS -u
#   BASH_ENV -u ENV -u PS4 /bin/sh scripts/install-quint-studio.sh --check`:
#   macOS /bin/sh is bash, which reads SHELLOPTS from the environment, and an
#   inherited SHELLOPTS=noexec makes it exit 0 without running a line, so a bare
#   `sh ... --check` can report a pass that checked nothing.
#
# The skip test is one program run by the pixi Python, for the install's skip,
# its check after the move and --check: .tools/quint-studio is a directory, not
# a link, holding exactly quint-studio.AppImage and .pachinko-stamp; the stamp,
# opened with O_NOFOLLOW, is a regular file holding exactly
# `version=<pinned version>` and `sha256=<pinned sha256>`, one line each; the
# AppImage, read with lstat, is a regular file, this user's, with one link and
# permission bits exactly 0555 (so 0500, which passes `test -x`, fails); and the
# SHA-256 of the AppImage, recomputed every time from a descriptor opened with
# O_NOFOLLOW whose fstat names the device and inode the lstat did, is the pinned
# one. The hash alone decides. version= is read from the final URL stable/latest
# redirected to when the pin was made, since the build prints none; it is
# recorded in the stamp and in every message, never checked against the build.
# A download whose final URL names another version, or none, is installed when
# its hash matches, with a note. Every SHA-256 is computed by the pixi Python's
# hashlib, not by shasum, a Perl script that reads PERL5OPT and PERL5LIB; curl
# runs with -q, so it reads no ~/.curlrc, and with -g, so no character of the
# URL is read as a glob. The script never runs the AppImage.
#
# The install lock, .tools/quint-studio.lock, follows the protocol of
# scripts/install-smolvm.sh: the name is checked without following it (a
# regular file, this user's, one link); an absent one is made by the pixi
# Python with O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW and mode 0600 and checked
# again; it is opened read-only on descriptor 9 (`exec 9<`, which never creates
# or writes), locked with `/usr/bin/lockf -s -t 0 9`, refused at once when busy
# (lockf exits 75), and the opened descriptor is checked to be the name's file
# (regular, this user's, one link, the same device and inode). The lock may
# hold no ACL entry that allows anything (read from /bin/ls -lde). The install
# mode holds it from before its skip test until it exits. --check takes none:
# its caller holds the lock, taken by this protocol before --check runs and
# held while it reads the install, so no install moves the tree under it. No
# tool removes its entry.
#
# The limits. A run leaves at .tools/quint-studio the old tree, its new tree or
# none; a new tree that fails the skip test after the move stays there, and any
# wrong tree fails the next --check. The temporary directory, made writable
# first, is removed before an install is reported and on every other exit the
# shell traps; when it cannot be (an immutable file in an old tree moved into
# it), the run exits 1, saying that the install is in place and passed its
# check and naming the directory to remove by hand. An uncatchable kill, or a
# signal between mktemp making the directory and returning its name, may leave
# one .tools/install-quint-studio.*, which nothing reuses and which is removed
# by hand. The installer runs the pin check, then reads the values with sed;
# the stamp records version= and sha256=, so an edit of either while it runs
# fails the next --check, while an edit of url= or reviewed= does not, and the
# gate checks the new values.
# .tools and the worktree are assumed writable only by this user, as for
# scripts/install-smolvm.sh; a process of the same user, or root, that races
# the script between a check and its use is outside what it guards.
#
# PATH is fixed on the first line, GREP_OPTIONS cleared and an exported shell
# function refused next, before any other command runs, since /bin/sh imports
# one at start-up in place of a command or a non-special builtin. The root is
# found with builtins only; every helper is named by its absolute path, Python
# by the pixi path. Files are made with umask 022.
set -eu
umask 022

case $0 in
    */*) here=${0%/*} ;;
    *) here=. ;;
esac
CDPATH='' cd -P -- "$here/.." || exit 1
root=$(pwd -P)
cd -- "$root"

LC_ALL=C
export LC_ALL

pin=tools/quint-studio/studio.txt
tools=.tools
tree=.tools/quint-studio
app=$tree/quint-studio.AppImage
stamp=$tree/.pachinko-stamp
lock=.tools/quint-studio.lock
py=$root/.pixi/envs/default/bin/python
nl='
'

mode=install
if [ $# -gt 0 ]; then
    if [ $# -eq 1 ] && [ "$1" = --check ]; then
        mode=check
    else
        printf '%s\n' 'usage: install-quint-studio.sh [--check]' >&2
        exit 2
    fi
fi

fail() {
    if [ "$mode" = check ]; then
        printf 'install-quint-studio --check: refused: %s\n' "$*" >&2
    else
        printf 'install-quint-studio: %s\n' "$*" >&2
    fi
    exit 1
}

say() {
    printf 'install-quint-studio: %s\n' "$*"
}

host="$(/usr/bin/uname -s) $(/usr/bin/uname -m)"
[ "$host" = 'Darwin arm64' ] ||
    fail "Quint Studio runs in the smolvm machine, on macOS on arm64 only (ruling 4, decision 0022); this host is $host"

status=0
/bin/sh scripts/check-quint-studio-pin.sh || status=$?
[ "$status" -eq 0 ] ||
    fail "$pin fails its check (scripts/check-quint-studio-pin.sh exit $status, above); fix the pin, then run just install-quint-studio"
url=$(/usr/bin/sed -n 's/^url=//p' "$pin")
version=$(/usr/bin/sed -n 's/^version=//p' "$pin")
sha=$(/usr/bin/sed -n 's/^sha256=//p' "$pin")

paths() {
    for p in "$tools" "$tree"; do
        if [ -L "$p" ]; then
            fail "$p is a symlink; it must be a directory inside this worktree. Remove the symlink itself (not its target), then run just install-quint-studio"
        fi
        if [ -e "$p" ] && [ ! -d "$p" ]; then
            fail "$p is not a directory. Remove it, then run just install-quint-studio"
        fi
    done
    for p in "$app" "$stamp"; do
        if [ -L "$p" ]; then
            fail "$p is a symlink; it must be a regular file this installer wrote. Remove the symlink itself (not its target), then run just install-quint-studio"
        fi
        if [ -e "$p" ] && [ ! -f "$p" ]; then
            fail "$p is not a regular file. Remove it, then run just install-quint-studio"
        fi
    done
}

python_ok() {
    [ -f "$py" ] && [ -x "$py" ] ||
        fail "pixi's Python, $py, is missing; run just initialize"
}

# The skip test, one process: exit 0 only when the tree $1 is the install of
# version $2 with sha256 $3 (the header lists what that means), else exit 1
# with the reason, one line, on standard error.
skip_program='
import hashlib, os, stat, sys

def fail(message):
    sys.stderr.write(message + "\n")
    sys.exit(1)

tree, version, sha = sys.argv[1], sys.argv[2], sys.argv[3]
app = os.path.join(tree, "quint-studio.AppImage")
stamp = os.path.join(tree, ".pachinko-stamp")
want = ("version=" + version + "\nsha256=" + sha + "\n").encode()
try:
    try:
        st = os.lstat(tree)
    except FileNotFoundError:
        fail("no tree at " + tree)
    if not stat.S_ISDIR(st.st_mode):
        fail(tree + " is not a directory")
    names = sorted(os.listdir(tree))
    if names != [".pachinko-stamp", "quint-studio.AppImage"]:
        fail(tree + " holds " + repr(names) + ", not exactly .pachinko-stamp and quint-studio.AppImage")
    fd = os.open(stamp, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            fail(stamp + " is not a regular file")
        found = handle.read(len(want) + 1)
    if found != want:
        fail("stamp mismatch: " + stamp + " does not hold exactly version=" + version + " and sha256=" + sha)
    st = os.lstat(app)
    if not stat.S_ISREG(st.st_mode):
        fail(app + " is not a regular file")
    if st.st_uid != os.getuid():
        fail(app + " is not owned by this user")
    if st.st_nlink != 1:
        fail(app + " has " + str(st.st_nlink) + " links, not 1")
    if stat.S_IMODE(st.st_mode) != 0o555:
        fail(app + " has mode " + format(stat.S_IMODE(st.st_mode), "04o") + ", not 0555")
    fd = os.open(app, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        opened = os.fstat(handle.fileno())
        if (opened.st_dev, opened.st_ino) != (st.st_dev, st.st_ino):
            fail(app + " was replaced between its check and its open")
        digest = hashlib.sha256()
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    if digest.hexdigest() != sha:
        fail("hash mismatch: " + app + " has sha256 " + digest.hexdigest() + ", not the pinned " + sha)
except OSError as error:
    fail(str(error).replace("\n", " "))
'

# Returns 1, with the reason in `reason`, unless the skip test passes. Called
# only as a condition, where set -e is off.
stamped_ok() {
    if reason=$("$py" -I -B -c "$skip_program" "$tree" "$version" "$sha" 2>&1); then
        return 0
    fi
    [ -n "$reason" ] || reason='the skip test failed and gave no reason'
    return 1
}

# Prints the SHA-256 of the file $1, computed with hashlib.
sha_program='
import hashlib, sys
digest = hashlib.sha256()
try:
    with open(sys.argv[1], "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
except OSError as error:
    sys.stderr.write("sha256: " + str(error) + "\n")
    sys.exit(1)
print(digest.hexdigest())
'

# Writes the stamp $1 with $2, made new without following a link.
stamp_program='
import os, sys
fd = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
with os.fdopen(fd, "w") as handle:
    handle.write(sys.argv[2])
'

# Checks the lock's name and, with `held`, that descriptor 9 is its file.
lock_program='
import os, stat, sys

def fail(message):
    sys.stderr.write("install lock: " + message + "\n")
    sys.exit(1)

action, name = sys.argv[1], sys.argv[2]

def checked():
    st = os.lstat(name)
    if not stat.S_ISREG(st.st_mode):
        fail(name + " is not a regular file")
    if st.st_uid != os.getuid():
        fail(name + " is not owned by this user")
    if st.st_nlink != 1:
        fail(name + " has " + str(st.st_nlink) + " links, not 1")
    return st

try:
    if action == "make":
        try:
            os.lstat(name)
        except FileNotFoundError:
            try:
                os.close(os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600))
            except FileExistsError:
                pass
        checked()
    elif action == "held":
        opened = os.fstat(9)
        st = checked()
        if not stat.S_ISREG(opened.st_mode) or opened.st_uid != os.getuid() or opened.st_nlink != 1:
            fail("the descriptor opened on " + name + " is not a regular file of this user with one link")
        if (opened.st_dev, opened.st_ino) != (st.st_dev, st.st_ino):
            fail(name + " was replaced between its check and its open")
    else:
        fail("unknown action " + action)
except OSError as error:
    fail(str(error))
'

# Takes the install lock on descriptor 9, held until this shell exits.
take_lock() {
    "$py" -I -B -c "$lock_program" make "$lock" ||
        fail "the install lock $lock cannot be used (above); if no just install-quint-studio is running in this worktree, remove $lock itself, then run just install-quint-studio"
    command exec 9<"$lock" || fail "cannot open the install lock $lock"
    status=0
    /usr/bin/lockf -s -t 0 9 || status=$?
    case $status in
        0) ;;
        75) fail "the install lock $lock is held by another process: another just install-quint-studio in this worktree. Wait for it to end, then run just install-quint-studio again" ;;
        *) fail "cannot take the install lock $lock (lockf exit $status)" ;;
    esac
    "$py" -I -B -c "$lock_program" held "$lock" ||
        fail "the install lock $lock fails its check (above); run just install-quint-studio again"
    # No ACL entry may allow anything, as the launcher's locks (scripts/smolvm.sh).
    acl=$(/bin/ls -lde -- "$lock") || fail "cannot read the ACL of the install lock $lock"
    case $acl in
        *' allow '*) fail "the install lock $lock has an ACL entry that allows access beyond its mode bits; remove it (chmod -N $lock), then run just install-quint-studio" ;;
    esac
}

# Removes the temporary directory, if one was made, and returns rm's status. It is
# made writable first, since an old tree moved into it may hold a directory without
# write permission; /bin/chmod -R follows no symbolic link.
remove_tmp() {
    [ -n "$tmp" ] || return 0
    /bin/chmod -R u+w "${tmp:?}" || :
    /bin/rm -rf -- "${tmp:?}"
}

# The EXIT trap: removes the temporary directory and, if that fails, names it.
cleanup() {
    remove_tmp ||
        printf 'install-quint-studio: the temporary directory %s could not be removed (above); remove it by hand (an immutable file in it needs chflags nouchg first)\n' "$tmp" >&2
}

check_mode() {
    paths
    python_ok
    stamped_ok ||
        fail "Quint Studio $version is not installed as $pin pins it ($reason); run just install-quint-studio"
    exit 0
}

install_mode() {
    paths
    python_ok
    [ -d "$tools" ] || /bin/mkdir -- "$tools" 2>/dev/null || :
    paths
    [ -d "$tools" ] || fail "cannot make $tools"
    take_lock
    paths
    if stamped_ok; then
        say "Quint Studio $version is installed and matches its stamp; nothing to do."
        exit 0
    fi
    say "installing Quint Studio $version into $tree: $reason"

    # The traps go first, so a signal once mktemp has returned still removes its
    # directory; one between mktemp making it and returning its name cannot.
    tmp=''
    trap 'cleanup' EXIT
    trap 'exit 1' HUP INT TERM
    tmp=$(/usr/bin/mktemp -d "$tools/install-quint-studio.XXXXXX") ||
        fail "cannot make a temporary directory under $tools"
    /bin/mkdir -- "$tmp/tree" || fail "cannot make $tmp/tree"
    new=$tmp/tree

    say "downloading $url"
    final=$(/usr/bin/curl -q -fsSL --proto '=https' --proto-redir '=https' --tlsv1.2 -g --max-filesize 1073741824 -o "$new/quint-studio.AppImage" -w '%{url_effective}' -- "$url") ||
        fail "the download of $url failed"
    h=$("$py" -I -B -c "$sha_program" "$new/quint-studio.AppImage") ||
        fail "cannot hash the downloaded AppImage"
    seen=$(printf '%s\n' "$final" | /usr/bin/sed -n 's|^https://[^/]*/dl/stable/\([^/]*\)/linux-x86_64-appimage/[^/]*$|\1|p')
    if [ "$h" != "$sha" ]; then
        {
            printf '%s\n' 'install-quint-studio: checksum mismatch: nothing was installed'
            printf 'install-quint-studio:   pinned sha256     %s\n' "$sha"
            printf 'install-quint-studio:   downloaded sha256 %s\n' "$h"
            printf 'install-quint-studio:   final URL         %s\n' "$final"
            printf 'install-quint-studio:   its version       %s\n' "${seen:-none in the URL}"
            printf '%s\n' 'install-quint-studio:   re-pin: docs/how-to/maintain-dependencies.md, "Quint Studio"'
        } >&2
        exit 1
    fi
    if [ -z "$seen" ]; then
        say "note: the final URL names no version; the hash matches the pin, so this build is installed as $version" >&2
    elif [ "$seen" != "$version" ]; then
        say "note: the final URL names version $seen, not $version; the hash matches the pin, so this build is installed as $version" >&2
    fi

    /bin/chmod 0555 "$new/quint-studio.AppImage" ||
        fail "cannot set the mode of the downloaded AppImage"
    "$py" -I -B -c "$stamp_program" "$new/.pachinko-stamp" "version=$version${nl}sha256=$sha$nl" ||
        fail "cannot write the stamp $new/.pachinko-stamp (above)"

    paths
    if [ -e "$tree" ] || [ -L "$tree" ]; then
        # Moving a directory to a new parent needs write permission on it, which
        # an old tree left at mode 0555 lacks; paths has refused a symbolic link.
        /bin/chmod u+w -- "$tree" 2>/dev/null || :
        /bin/mv -- "$tree" "$tmp/old" ||
            fail "cannot move the old tree $tree aside (above); if it is not yours or not writable, remove it, then run just install-quint-studio"
    fi
    if [ -e "$tree" ] || [ -L "$tree" ]; then
        fail "$tree reappeared while installing, so another process is writing it; run just install-quint-studio again once it has finished"
    fi
    /bin/mv -- "$new" "$tree" || fail "cannot move the new tree into $tree"
    stamped_ok ||
        fail "the installed tree fails its own check ($reason); another process may have written it; run just install-quint-studio again"
    # The temporary directory, which now holds the old tree, goes before the install
    # is reported, so a run that reports one has left nothing behind.
    if ! remove_tmp; then
        left=$tmp
        tmp=''
        fail "Quint Studio $version is installed in $tree and passed its check, but the temporary directory $left, which holds the old tree, could not be removed (above); remove $left by hand (an immutable file in it needs chflags nouchg first)"
    fi
    tmp=''
    say "installed Quint Studio $version (sha256 $sha) into $tree."
}

if [ "$mode" = check ]; then
    check_mode
else
    install_mode
fi
