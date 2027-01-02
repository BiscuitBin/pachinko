#!/bin/sh
# The Gleam service as a program: run_gleam_serve.sh serve [FLAG VALUE]...
# It runs what `gleam export erlang-shipment` built, with the Erlang of the pixi
# environment, and ends with the exit status of the service.
#
# This shell stays, because Erlang cannot handle SIGINT. It sends SIGTERM on for
# SIGTERM and for SIGINT, and +Bi makes Erlang itself ignore the SIGINT that Ctrl-C
# sends to both. Without this shell Erlang would go on alone after a SIGKILL. So its
# standard input is a pipe that only this shell holds open: it ends with the shell,
# and -ends_with_stdin tells the service to end with it.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
program="$root/gleam/build/erlang-shipment"
if [ ! -d "$program" ]; then
  printf '%s\n' 'the Gleam service is not built; run just gleam-serve' >&2
  exit 1
fi
PATH="$root/.pixi/envs/default/bin:$PATH"
# Erlang takes flags and paths from variables such as ERL_FLAGS, and the service
# reads no variable (docs/reference/configuration.md).
for name in $(env | sed -n 's/^\(ERL_[A-Za-z0-9_]*\)=.*/\1/p'); do
  unset "$name"
done

service=
signalled=
stop() {
  signalled=yes
  [ -z "$service" ] || kill -TERM "$service" 2>/dev/null || :
}
trap stop INT TERM

folder=$(mktemp -d)
mkfifo "$folder/pipe"
# Opened for both, so that it does not wait for a reader.
exec 3<>"$folder/pipe"
exec 4<"$folder/pipe"
rm -r "$folder"

# - multi_time_warp: the clock of the service needs it, and checks it.
# - no_dot_erlang: Erlang would run the file .erlang of the user.
# - ERL_CRASH_DUMP_SECONDS 0: writes no erl_crash.dump.
# - logger: Erlang logs to standard output otherwise.
erl +C multi_time_warp +Bi -noinput -boot no_dot_erlang \
  -env ERL_CRASH_DUMP_SECONDS 0 \
  -kernel logger '[{handler, default, logger_std_h, #{config => #{type => standard_error}}}]' \
  -pa "$program"/*/ebin -ends_with_stdin \
  -eval 'pachinko@@main:run(pachinko)' -extra "$@" <&4 3>&- 4<&- &
service=$!
exec 4<&-
# The signal can have come before the service had a process id.
[ -z "$signalled" ] || stop

# `wait` also returns when a signal comes. The shell may forget a process once it
# has returned its status, and says 127 the next time.
status=0
while :; do
  signalled=
  ended=0
  wait "$service" || ended=$?
  [ "$ended" -eq 127 ] || status=$ended
  [ -n "$signalled" ] || break
done
exit "$status"
