#!/bin/sh
# Provisions the Quint Studio machine (decision 0022). `just studio up` runs it once, as
# root under /bin/sh (dash) in the guest, on a machine it has just made, from a copy on
# the guest's disk whose SHA-256 it checked against the hash it computed on the host:
#
#   provision.sh <W> <G> <timestamp> <studio-sha256> <wrapper-sha256> <digest>
#
# W is the worktree (mounted read-only at its own path), G its common git directory,
# timestamp the snapshot.debian.org timestamp of tools/quint-studio/snapshot.txt, then
# the pinned AppImage's SHA-256, git-wrapper.sh's SHA-256 and the machine's digest. In
# order, each step ending in its exit status in /root/.pachinko-studio/provision.log:
#
#   1. sources: the image's package sources are replaced by the one snapshot (ruling 10;
#      http, since the image has no CA certificates, with apt's Release signatures still
#      checked; check-valid-until=no, since a fixed snapshot's Valid-Until lapses), the
#      indexes fetched again, and every index target must come from that snapshot;
#   2. install: no fallback; the image's package tuples are recorded first;
#   3. record: /root/.pachinko-studio/packages.txt, one line per installed package, its
#      tuple and either `image` or the snapshot URL its archive came from (its `Get:`
#      line); a `Get:` line from anywhere else, or a new or changed tuple with no such
#      line, fails. `provision.sh record <apt log> <timestamp>` runs this step alone on a
#      copy of the log and prints the record instead of writing it;
#   4. wrapper: git-wrapper.sh copied, hashed, installed as /usr/bin/git in front of the
#      diverted /usr/bin/git.real, with /etc/pachinko-studio/git-common-dir holding G;
#   5. safe.directory for W;
#   6. extraction: the AppImage copied to the guest's disk, hashed against the pin, run
#      under Rosetta to extract, the copy removed, then the stamp
#      extracted-from.sha256 written last, and the tree moved into /opt/quint-studio;
#   7. the completion record, /root/.pachinko-studio/provisioned, written LAST, with
#      digest=, studio-sha256= and snapshot=.
#
# Any failure exits non-zero and writes no completion record; `just studio up` then
# keeps the machine stopped and refuses it until `just studio down`.
set -eu
umask 022

nl='
'
s=/root/.pachinko-studio
log=/root/.pachinko-studio/provision.log

fail() {
    printf 'provision: %s\n' "$*" >&2
    exit 1
}

# True when $1 is 64 lowercase hex digits.
hex64() {
    case $1 in
        '' | *[!0-9a-f]*) return 1 ;;
    esac
    [ "${#1}" -eq 64 ]
}

check_ts() { # YYYYMMDDTHHMMSSZ, as tools/quint-studio/snapshot.txt holds it
    case $1 in
        [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]T[0-9][0-9][0-9][0-9][0-9][0-9]Z) ;;
        *) fail "the snapshot timestamp '$1' is not YYYYMMDDTHHMMSSZ" ;;
    esac
}

check_path() { # check_path <what> <value>: absolute, no newline
    case $2 in
        *"$nl"*) fail "$1 holds a newline" ;;
        /*) ;;
        *) fail "$1 '$2' is not an absolute path" ;;
    esac
}

# record <apt log> <timestamp> <before list> <output>: the package record (step 3).
# Every `Get:` line of the log must name one of the two snapshot URLs exactly, then a
# space and the suite; each package line, `Get:<n> <url> <suite>/<component> <arch>
# <package> <arch> <version> [<size>]`, is joined to the installed tuples on package,
# version and architecture.
record() {
    r_log=$1 r_ts=$2 r_before=$3 r_out=$4
    [ -f "$r_log" ] || fail "no apt log at $r_log"
    [ -f "$r_before" ] || fail "no list of the image's packages at $r_before"
    tuples=$(dpkg-query -W -f "\${Package} \${Version} \${Architecture}\n") ||
        fail "dpkg-query cannot list the installed packages"
    [ -n "$tuples" ] || fail "dpkg-query lists no installed package"
    gets=$(awk -v a="http://snapshot.debian.org/archive/debian/$r_ts" \
        -v b="http://snapshot.debian.org/archive/debian-security/$r_ts" '
        /^Get:/ {
            if (($2 != a && $2 != b) || NF < 4) {
                print "bad " $0
                bad = 1
                next
            }
            if (NF >= 7 && $3 ~ /\//) print "pkg " $5 " " $7 " " $6 " " $2
        }
        END { exit bad }' "$r_log") || {
        printf '%s\n' "$gets" | sed -n 's/^bad /provision: a Get: line not from the snapshot: /p' >&2
        fail "the apt log $r_log fetched from outside the snapshot $r_ts"
    }
    out=''
    old_ifs=$IFS
    IFS=$nl
    set -f
    for t in $tuples; do
        if grep -qxF -- "$t" "$r_before"; then
            out="$out$t image$nl"
            continue
        fi
        url=$(printf '%s\n' "$gets" | awk -v t="$t" '
            $1 == "pkg" && ($2 " " $3 " " $4) == t { print $5; n++ }
            END { exit n == 1 ? 0 : 1 }') ||
            fail "the package $t is new or changed, and the apt log has not exactly one snapshot Get: line for it"
        out="$out$t $url$nl"
    done
    set +f
    IFS=$old_ifs
    if [ "$r_out" = - ]; then
        printf '%s' "$out"
    else
        rm -f "$r_out.new"
        printf '%s' "$out" >"$r_out.new"
        mv "$r_out.new" "$r_out"
    fi
}

if [ "${1-}" = record ]; then
    [ $# -eq 3 ] || fail "usage: provision.sh record <apt log> <timestamp>"
    check_ts "$3"
    record "$2" "$3" "$s/packages-before.txt" -
    exit 0
fi

[ $# -eq 6 ] || fail "usage: provision.sh <W> <G> <timestamp> <studio-sha256> <wrapper-sha256> <digest>"
W=$1 G=$2 ts=$3 studio_sha=$4 wrapper_sha=$5 digest=$6
check_path W "$W"
check_path G "$G"
check_ts "$ts"
hex64 "$studio_sha" || fail "the Studio SHA-256 is not 64 lowercase hex digits"
hex64 "$wrapper_sha" || fail "the wrapper SHA-256 is not 64 lowercase hex digits"
hex64 "$digest" || fail "the digest is not 64 lowercase hex digits"

[ -d "$s" ] || mkdir -m 0700 "$s"
chmod 0700 "$s"
[ ! -e "$s/provisioned" ] || fail "$s/provisioned exists: this machine was provisioned already"
exec >>"$log" 2>&1

current=''
trap 'rc=$?; [ "$rc" -eq 0 ] || printf "provision: step %s failed (exit %s); no completion record written\n" "${current:-arguments}" "$rc"' EXIT
begin() {
    current=$1
    printf 'provision: step %s\n' "$1"
}
done_step() {
    printf 'provision: step %s: exit 0\n' "$current"
}

begin sources
rm -f /etc/apt/sources.list
rm -f /etc/apt/sources.list.d/*
printf '%s\n' \
    "deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/$ts/ trixie main" \
    "deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/$ts/ trixie-updates main" \
    "deb [check-valid-until=no] http://snapshot.debian.org/archive/debian-security/$ts/ trixie-security main" \
    >/etc/apt/sources.list.d/pachinko-snapshot.list
rm -rf /var/lib/apt/lists/*
apt-get update --error-on=any
targets=$(apt-get indextargets --format "\$(URI)") || fail "apt-get indextargets failed"
[ -n "$targets" ] || fail "apt-get indextargets lists no index"
old_ifs=$IFS
IFS=$nl
set -f
for u in $targets; do
    case $u in
        "http://snapshot.debian.org/archive/debian/$ts/"* | "http://snapshot.debian.org/archive/debian-security/$ts/"*) ;;
        *) fail "an index target is not from the snapshot $ts: $u" ;;
    esac
done
set +f
IFS=$old_ifs
done_step

begin install
for deb in /var/cache/apt/archives/*.deb; do
    [ ! -e "$deb" ] || fail "a package archive is cached already: $deb"
done
before=$(dpkg-query -W -f "\${Package} \${Version} \${Architecture}\n") ||
    fail "dpkg-query cannot list the image's packages"
[ -n "$before" ] || fail "dpkg-query lists no package in the image"
printf '%s\n' "$before" >"$s/packages-before.txt"
rc=0
DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends \
    libfontconfig1 libwayland-client0 libx11-6 libfribidi0 libfreetype6 libxcb1 libexpat1 \
    libharfbuzz0b libgbm1 libdrm2 libgpg-error0 libgl1 libegl1 libx11-xcb1 libcom-err2 \
    ca-certificates git curl >"$s/apt-install.log" 2>&1 || rc=$?
if [ "$rc" -ne 0 ]; then
    tail -n 20 "$s/apt-install.log"
    fail "apt-get install exited $rc"
fi
done_step

begin record
record "$s/apt-install.log" "$ts" "$s/packages-before.txt" "$s/packages.txt"
printf 'provision: %s packages recorded, %s new\n' "$(wc -l <"$s/packages.txt")" "$(grep -vc ' image$' "$s/packages.txt")"
done_step

begin wrapper
rm -f /root/.pachinko-studio/git-wrapper.sh
cp "$W/tools/quint-studio/git-wrapper.sh" /root/.pachinko-studio/git-wrapper.sh
got=$(sha256sum </root/.pachinko-studio/git-wrapper.sh | cut -c1-64)
[ "$got" = "$wrapper_sha" ] || fail "the copied git-wrapper.sh has SHA-256 $got, not $wrapper_sha"
dpkg-divert --local --rename --add --divert /usr/bin/git.real /usr/bin/git
install -m 0755 /root/.pachinko-studio/git-wrapper.sh /usr/bin/git
mkdir -m 0755 /etc/pachinko-studio
printf '%s\n' "$G" >/etc/pachinko-studio/git-common-dir
chmod 0644 /etc/pachinko-studio/git-common-dir
mkdir -m 0700 /root/.pachinko-git-objects
done_step

begin safe-directory
HOME=/root git config --global --add safe.directory "$W"
done_step

begin extraction
rm -rf /opt/quint-studio.new
mkdir /opt/quint-studio.new
cp "$W/.tools/quint-studio/quint-studio.AppImage" /opt/quint-studio.new/studio.AppImage
chmod 0444 /opt/quint-studio.new/studio.AppImage
got=$(sha256sum </opt/quint-studio.new/studio.AppImage | cut -c1-64)
[ "$got" = "$studio_sha" ] || fail "the AppImage copied to the guest has SHA-256 $got, not the pinned $studio_sha"
(cd /opt/quint-studio.new && /mnt/rosetta/rosetta ./studio.AppImage --appimage-extract >/dev/null)
test -x /opt/quint-studio.new/squashfs-root/AppRun || fail "the extraction made no squashfs-root/AppRun"
rm /opt/quint-studio.new/studio.AppImage
printf '%s\n' "$studio_sha" >/opt/quint-studio.new/extracted-from.sha256
if [ -e /opt/quint-studio ]; then
    rm -rf /opt/quint-studio.old
    mv /opt/quint-studio /opt/quint-studio.old
fi
mv /opt/quint-studio.new /opt/quint-studio
rm -rf /opt/quint-studio.old
done_step

begin completion
printf 'digest=%s\nstudio-sha256=%s\nsnapshot=%s\n' "$digest" "$studio_sha" "$ts" >"$s/provisioned.new"
mv "$s/provisioned.new" "$s/provisioned"
done_step
