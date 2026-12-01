#!/bin/sh
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH
# grep reads GREP_OPTIONS, which could make the guard below or a check of the
# pin pass (-i, -x); a function exported to /bin/sh cannot shadow `unset`.
unset GREP_OPTIONS
/usr/bin/env | /usr/bin/grep -q '^BASH_FUNC_'
case $? in
    1) ;;
    0)
        /usr/bin/printf '%s\n' 'check-quint-studio-pin: refused: the environment exports a shell function (BASH_FUNC_...), which /bin/sh would run in place of a command of this script; unset it, then run again' >&2
        exit 1
        ;;
    *)
        /usr/bin/printf '%s\n' 'check-quint-studio-pin: refused: cannot read the environment to check it for an exported shell function' >&2
        exit 1
        ;;
esac
# Gate 2's check of tools/quint-studio/studio.txt, Quint Studio's pin (decision
# 0022). Offline and read-only; it reads only the pin file, as it is in the
# checkout, so it fires in CI, where nothing is installed, and it never reads the
# clock, so its answer does not change from one day to the next. It fails, exit 1,
# unless every byte of the file is printable ASCII, a tab or a newline (checked
# first, so no NUL, CR, other control byte or non-ASCII byte reaches a later
# test), and the file holds exactly the keys url=, version=, sha256= and reviewed=,
# once each, beside blank (empty or whitespace-only) and `#` lines; url= is
# https:// followed by no whitespace, control character, `[`, `]`, `{` or `}`
# (curl would read the last four as a URL glob); version= is x.y.z, as read from
# the final URL stable/latest redirects to (the build prints none); sha256= is 64
# lowercase hex digits; and reviewed= is a calendar date, YYYY-MM-DD, the year
# from 1000. A symbolic link at tools, tools/quint-studio or the pin file is
# refused, so the pin is read from the checkout itself. Each failure of the pin
# prints `tools/quint-studio/studio.txt: <key>: <reason>`. The file is read with
# tr, grep and sed, never sourced. PATH is fixed on the first line, GREP_OPTIONS
# cleared and an exported shell function refused next (as is an environment that
# cannot be read); the root is found with shell builtins and every helper is
# named by its absolute path, so none is looked up on the caller's PATH. It runs
# under any POSIX sh: macOS /bin/sh and CI's dash.
set -eu

case $0 in
    */*) here=${0%/*} ;;
    *) here=. ;;
esac
CDPATH='' cd -- "$here/.." || exit 1
LC_ALL=C
export LC_ALL

pin=tools/quint-studio/studio.txt

fail() {
    /usr/bin/printf '%s: %s: %s\n' "$pin" "$1" "$2" >&2
    exit 1
}

for p in tools tools/quint-studio "$pin"; do
    [ ! -L "$p" ] || fail file "$p is a symbolic link; the pin must be read from the checkout itself"
done
[ -f "$pin" ] || fail file "missing, or not a regular file"
[ -r "$pin" ] || fail file "unreadable"

# Before any other read of the content: every byte is printable ASCII, a tab or a
# newline. tr deletes those, and cmp finds the rest, or E when tr fails. No byte
# passes through a shell variable here, since command substitution drops a NUL.
{ /usr/bin/tr -d '\11\12\40-\176' <"$pin" || /usr/bin/printf E; } | /usr/bin/cmp -s - /dev/null ||
    fail file "holds a byte that is not printable ASCII, tab or newline"

# Any line that is not blank, a comment or one of the four keys. grep exits 1
# when it selects nothing, which is the passing case; any other status fails.
other=$(/usr/bin/grep -Evx -e '#.*' -e '[[:space:]]*' -e '(url|version|sha256|reviewed)=.*' "$pin") && status=0 || status=$?
case $status in
    0)
        line=$(/usr/bin/printf '%s\n' "$other" | /usr/bin/sed -n 1p)
        key=${line%%=*}
        [ "$key" != "$line" ] || key=line
        fail "$key" "not one of url=, version=, sha256= or reviewed=, a comment or blank: $line"
        ;;
    1) ;;
    *) fail file "cannot be read" ;;
esac

for key in url version sha256 reviewed; do
    # grep -c prints 0 and exits 1 when nothing matches; an empty count fails below.
    count=$(/usr/bin/grep -c "^$key=" "$pin") || :
    [ "$count" = 1 ] || fail "$key" "must appear exactly once; it appears ${count:-0} times"
done

url=$(/usr/bin/sed -n 's/^url=//p' "$pin")
version=$(/usr/bin/sed -n 's/^version=//p' "$pin")
sha256=$(/usr/bin/sed -n 's/^sha256=//p' "$pin")
reviewed=$(/usr/bin/sed -n 's/^reviewed=//p' "$pin")

/usr/bin/printf '%s\n' "$url" | /usr/bin/grep -Eqx 'https://[^][{}[:space:][:cntrl:]]+' ||
    fail url "'$url' is not https:// followed by no whitespace, control character, [, ], { or }"
/usr/bin/printf '%s\n' "$version" | /usr/bin/grep -Eqx '[0-9]+\.[0-9]+\.[0-9]+' ||
    fail version "'$version' is not x.y.z"
/usr/bin/printf '%s\n' "$sha256" | /usr/bin/grep -Eqx '[0-9a-f]{64}' ||
    fail sha256 "'$sha256' is not 64 lowercase hex digits"

# The date: its shape first, then the month and the day by arithmetic, each
# stripped of one leading 0 so that sh never reads 08 or 09 as octal; the year
# starts with 1 to 9, so it never does.
case $reviewed in
    [1-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]) ;;
    *) fail reviewed "'$reviewed' is not a date, YYYY-MM-DD" ;;
esac
year=${reviewed%%-*}
rest=${reviewed#*-}
month=${rest%%-*}
day=${rest#*-}
month=${month#0}
day=${day#0}
[ "$month" -ge 1 ] && [ "$month" -le 12 ] ||
    fail reviewed "'$reviewed' is not a date: month $month"
case $month in
    2)
        if [ $((year % 4)) -eq 0 ] && { [ $((year % 100)) -ne 0 ] || [ $((year % 400)) -eq 0 ]; }; then
            last=29
        else
            last=28
        fi
        ;;
    4 | 6 | 9 | 11) last=30 ;;
    *) last=31 ;;
esac
[ "$day" -ge 1 ] && [ "$day" -le "$last" ] ||
    fail reviewed "'$reviewed' is not a date: month $month has no day $day"
