#!/bin/sh
# The guest's git (decision 0024, ruling 7): tools/quint-studio/provision.sh installs it
# as /usr/bin/git in the Quint Studio machine, in front of the real git, diverted to
# /usr/bin/git.real. When the repository's common directory, as the real git prints it
# in absolute form for this call's own leading options and environment, is exactly the
# mounted common directory (the one line of $conf), and the caller sets no object
# directory, new objects go to a directory on the machine's own disk and the mounted
# objects are read as an alternate; the mounted directory is read-only, so nothing
# reaches the host's repository either way. Otherwise nothing changes. `init` and
# `clone`, which make another repository, are never redirected. A redirect this wrapper
# exported to a parent call (marked by PACHINKO_GIT_REDIRECT) is not the caller's own:
# it is undone, and this call's repository decides again. An alias expanded inside git
# runs under the redirect of the call that expanded it (claim 12's bound).
#
# Every call is passed on, and its exit status returned. One line per call is appended
# to $record on the machine's disk, built whole and written by one printf: the UTC time,
# rc=<exit status>, redirect=yes|no, cwd=, then each argument in brackets, a newline in
# it replaced by a space. A failed append is not silenced: the wrapper says so on
# standard error and exits 125 in place of git's status, so a call missing from the
# record fails. A signal to the wrapper does not reach git.real, a child, not exec'd.
# The four lines below are the wrapper's only constants (ai_tmp tests substitute them).
real=/usr/bin/git.real
objects=/root/.pachinko-git-objects
conf=/etc/pachinko-studio/git-common-dir
record=/root/.pachinko-studio/git-calls.log
nl='
'
redirect=no
mounted=''
if [ -f "$conf" ]; then
    mounted=$(cat "$conf")
fi
# Undo a redirect this wrapper set for a parent call: drop the marker, the object
# directory and the alternate entry it put first.
if [ -n "${PACHINKO_GIT_REDIRECT-}" ] && [ "${GIT_OBJECT_DIRECTORY-}" = "$PACHINKO_GIT_REDIRECT" ]; then
    unset GIT_OBJECT_DIRECTORY PACHINKO_GIT_REDIRECT
    if [ -n "$mounted" ] && [ -n "${GIT_ALTERNATE_OBJECT_DIRECTORIES+set}" ]; then
        case $GIT_ALTERNATE_OBJECT_DIRECTORIES in
            "$mounted/objects") unset GIT_ALTERNATE_OBJECT_DIRECTORIES ;;
            "$mounted/objects:"*) GIT_ALTERNATE_OBJECT_DIRECTORIES=${GIT_ALTERNATE_OBJECT_DIRECTORIES#"$mounted/objects:"} ;;
        esac
    fi
fi
if [ -z "${GIT_OBJECT_DIRECTORY-}" ] && [ -n "$mounted" ]; then
    # The caller's leading global options, as git's own parser takes them. The first
    # word that is not one ends the scan and is the subcommand; an unknown option ends
    # it with no redirect.
    n=0 i=0 want=0 known=yes sub=''
    for a in "$@"; do
        i=$((i + 1))
        if [ "$want" -eq 1 ]; then
            want=0 n=$i
            continue
        fi
        case $a in
            -C | -c | --git-dir | --work-tree | --namespace | --config-env | --super-prefix)
                want=1 n=$i
                ;;
            --git-dir=* | --work-tree=* | --namespace=* | --config-env=* | --super-prefix=* | \
                --bare | --no-replace-objects | --no-lazy-fetch | --literal-pathspecs | \
                --glob-pathspecs | --noglob-pathspecs | --icase-pathspecs | \
                --no-optional-locks | -p | --paginate | -P | --no-pager | --no-advice)
                n=$i
                ;;
            -*)
                known=no
                break
                ;;
            *)
                sub=$a
                break
                ;;
        esac
    done
    if [ "$known" = yes ] && [ "$want" -eq 0 ] && [ "$sub" != init ] && [ "$sub" != clone ]; then
        lead='' j=1
        while [ "$j" -le "$n" ]; do
            lead="$lead \"\${$j}\""
            j=$((j + 1))
        done
        common=$(eval "\"\$real\"$lead rev-parse --path-format=absolute --git-common-dir" 2>/dev/null) || common=''
        if [ "$common" = "$mounted" ]; then
            GIT_OBJECT_DIRECTORY=$objects
            GIT_ALTERNATE_OBJECT_DIRECTORIES=$mounted/objects${GIT_ALTERNATE_OBJECT_DIRECTORIES:+:$GIT_ALTERNATE_OBJECT_DIRECTORIES}
            PACHINKO_GIT_REDIRECT=$objects
            export GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES PACHINKO_GIT_REDIRECT
            redirect=yes
        fi
    fi
fi
# Sets flat to $1 with each newline replaced by a space, so a record line stays one line.
flatten() {
    flat=$1
    while :; do
        case $flat in
            *"$nl"*) flat="${flat%%"$nl"*} ${flat#*"$nl"}" ;;
            *) return 0 ;;
        esac
    done
}
rc=0
"$real" "$@" || rc=$?
flatten "$PWD"
line="$(date -u '+%Y-%m-%dT%H:%M:%SZ') rc=$rc redirect=$redirect cwd=$flat args:"
for a in "$@"; do
    flatten "$a"
    line="$line [$flat]"
done
if ! printf '%s\n' "$line" >>"$record"; then
    printf '%s\n' 'git-wrapper: cannot write the call record' >&2
    exit 125
fi
exit "$rc"
