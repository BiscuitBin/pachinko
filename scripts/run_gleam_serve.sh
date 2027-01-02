#!/bin/sh
# The Gleam service as a program: run_gleam_serve.sh serve [FLAG VALUE]...
# It runs what `gleam export erlang-shipment` built, with the Erlang of the pixi
# environment, and ends with the exit status of the service.
#
# This shell stays, because Erlang cannot handle SIGINT. It sends SIGTERM on for
# SIGTERM and for SIGINT, and +Bi makes Erlang itself ignore the SIGINT that Ctrl-C
# sends to both. A script that starts this with `&` turns SIGINT off for it, and a
# shell cannot turn that on again. SIGTERM works then too. Two things tie the service to this shell, whose process id it gets
# with -launcher:
#
# - Erlang loses a signal that comes while it starts. So the service sends SIGUSR1
#   when it can take one, and a signal that came before that waits here.
# - After a SIGKILL of this shell, Erlang would go on alone. So the standard input of
#   the service is a pipe that only this shell holds open, and the service ends when
#   its input does.
#
# The program waits, without a limit, for a reader of standard output or error that
# does not read.
set -eu
# With CDPATH, cd can go elsewhere, and prints where.
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)
program="$root/gleam/build/erlang-shipment"
if [ ! -d "$program/pachinko/ebin" ]; then
  printf '%s\n' 'the Gleam service is not built; run just gleam-serve' >&2
  exit 1
fi
PATH="$root/.pixi/envs/default/bin:$PATH"
# Erlang takes flags and paths from variables such as ERL_FLAGS, and the service
# reads no variable (docs/reference/configuration.md). In another locale than C, sed
# fails for a variable that is no text.
for name in $(env | LC_ALL=C sed -n 's/^\(ERL_[A-Za-z0-9_]*\)=.*/\1/p'); do
  unset "$name"
done

service=
listens=
stops=
interrupted=
pass_on() {
  interrupted=yes
  [ -z "$service" ] || [ -z "$listens" ] || [ -z "$stops" ] || kill -TERM "$service" 2>/dev/null || :
}
trap 'listens=yes; pass_on' USR1
trap 'stops=yes; pass_on' INT TERM

folder=$(mktemp -d)
mkfifo "$folder/pipe"
# Opened for both, so that it does not wait for a reader.
exec 3<>"$folder/pipe"
exec 4<"$folder/pipe"
rm -r "$folder"

# - multi_time_warp: the clock of the service needs it, and checks it.
# - no_dot_erlang: Erlang would run the file .erlang of the user.
# - ERL_CRASH_DUMP_SECONDS 0: writes no erl_crash.dump.
# - logger: until the service sets up its log, Erlang logs to standard output
#   otherwise.
erl +C multi_time_warp +Bi -noinput -boot no_dot_erlang \
  -env ERL_CRASH_DUMP_SECONDS 0 \
  -kernel logger '[{handler, default, logger_std_h, #{config => #{type => standard_error}}}]' \
  -pa "$program"/*/ebin -launcher $$ \
  -eval 'pachinko@@main:run(pachinko)' -extra "$@" <&4 3>&- 4<&- &
service=$!
exec 4<&-
# SIGUSR1 can have come before the process id was known here.
pass_on

# `wait` also returns when a signal comes. The shell may forget a process once it
# has returned its status, and says 127 the next time. The first time, 127 says that
# there is no erl.
status=
while :; do
  interrupted=
  ended=0
  wait "$service" || ended=$?
  [ "$ended" -eq 127 ] && [ -n "$status" ] || status=$ended
  [ -n "$interrupted" ] || break
done
exit "$status"
