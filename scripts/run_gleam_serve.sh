#!/bin/sh
# The Gleam service as a program: run_gleam_serve.sh serve [FLAG VALUE]...
# It runs what `gleam export erlang-shipment` built, with the Erlang of the pixi
# environment, and ends with the exit status of the service.
#
# This shell stays, because Erlang cannot handle SIGINT, and because it loses a signal
# that comes while it starts. The standard input of the service is a pipe that only
# this shell holds open. For a SIGTERM or SIGINT this shell writes to it, and the pipe
# keeps that until the service reads it. If this shell is gone, as after a SIGKILL, the
# input ends and the service ends with it.
#
# +Bi makes Erlang itself ignore the SIGINT that Ctrl-C sends to both. A script that
# starts this with `&` turns SIGINT off for it, and a shell cannot turn that on again.
# SIGTERM works then too.
#
# The program waits, without a limit, for a reader of standard output or error that
# does not read.
set -eu

folder=
is_open=
service=
interrupted=
# A stop before the service is there is a clean stop too. Ctrl-C goes to each process
# here, so 130 or 143 is the status of a command, or of an Erlang that only starts.
trap '
  status=$?
  [ -z "$folder" ] || rm -rf "$folder"
  [ -n "$service" ] || [ -z "$interrupted" ] || status=0
  case $status in 130 | 143) status=0 ;; esac
  exit "$status"
' EXIT
trap 'interrupted=yes; [ -z "$is_open" ] || printf . >&3' INT TERM

# With CDPATH, cd can go elsewhere, and prints where.
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)
program="$root/gleam/build/erlang-shipment"
if [ ! -d "$program/pachinko/ebin" ]; then
  printf '%s\n' 'the Gleam service is not built; run just gleam-serve' >&2
  exit 1
fi
PATH="$root/.pixi/envs/default/bin:$PATH"
if ! command -v erl >/dev/null; then
  printf '%s\n' 'there is no Erlang; run just initialize' >&2
  exit 1
fi
# Erlang takes flags and paths from variables such as ERL_FLAGS, and the service
# reads no variable (docs/reference/configuration.md). In another locale than C, sed
# fails for a variable that is no text.
for name in $(env | LC_ALL=C sed -n 's/^\(ERL_[A-Za-z0-9_]*\)=.*/\1/p'); do
  unset "$name"
done

# No signal ends these commands halfway, or the folder would stay.
folder=$(
  trap '' INT TERM
  made=$(mktemp -d) || exit 1
  mkfifo "$made/pipe" || { rm -rf "$made"; exit 1; }
  printf '%s' "$made"
) || {
  printf '%s\n' 'there is no pipe for the signals: mktemp or mkfifo failed' >&2
  exit 1
}
# Opened for both, so that it does not wait for a reader.
exec 3<>"$folder/pipe"
exec 4<"$folder/pipe"
(trap '' INT TERM; rm -r "$folder")
folder=
is_open=yes
[ -z "$interrupted" ] || exit 0

# - multi_time_warp: the clock of the service needs it, and checks it.
# - no_dot_erlang: Erlang would run the file .erlang of the user.
# - ERL_CRASH_DUMP_SECONDS 0: writes no erl_crash.dump.
# - logger: until the service sets up its log, Erlang logs to standard output
#   otherwise.
erl +C multi_time_warp +Bi -noinput -boot no_dot_erlang \
  -env ERL_CRASH_DUMP_SECONDS 0 \
  -kernel logger '[{handler, default, logger_std_h, #{config => #{type => standard_error}}}]' \
  -pa "$program"/*/ebin -stopped_by_stdin \
  -eval 'pachinko@@main:run(pachinko)' -extra "$@" <&4 3>&- 4<&- &
service=$!
exec 4<&-
# `wait` also returns when a signal comes. If that comes just after the service has
# ended, the shell may have forgotten the service, and says 127.
status=1
while :; do
  interrupted=
  ended=0
  wait "$service" 2>/dev/null || ended=$?
  [ "$ended" -eq 127 ] || status=$ended
  [ -n "$interrupted" ] || break
done
exit "$status"
