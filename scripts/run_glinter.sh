#!/bin/sh
# Runs glinter, and fails where glinter would pass without having linted
# everything. glinter 2.19.2 skips a file that it cannot read or parse, and uses
# its default rules if it cannot parse gleam.toml. It reports each on standard
# error as `Error: ` or `Warning: `, and still exits 0. Gleam's own messages begin
# in lower case and come with their own exit status.
#
# Run it in the folder of gleam.toml. Arguments go to glinter. Taken from
# scripts/checks/run_glinter.sh in BiscuitBin/knarr.
set -u
# Standard output goes straight through on descriptor 3; standard error is kept
# and printed after it.
exec 3>&1
errors=$(gleam run --no-print-progress -m glinter "$@" 2>&1 1>&3 3>&-)
status=$?
exec 3>&-
[ -z "$errors" ] || printf '%s\n' "$errors" >&2
if printf '%s\n' "$errors" | grep -Eq '^(Error|Warning): '; then
  printf '%s\n' 'glinter skipped input that it could not read or parse, named above' >&2
  [ "$status" -ne 0 ] || status=1
fi
exit "$status"
