%% What the program `serve` needs of Erlang and cannot say in Gleam: signals, the
%% log on standard error, and the end of the VM.
-module(pachinko_serve_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-behaviour(gen_event).
-export([arguments/0, on_stop_signal/1, end_program/1, hold_log/0, open_log/2, log/2, log_lazily/2]).
-export([init/1, handle_event/2, handle_call/2]).

%% argv fails for an argument that is no UTF-8 text.
arguments() ->
    try argv:load() of
        {argv, _Runtime, _Program, Arguments} -> {ok, Arguments}
    catch
        error:badarg -> {error, nil}
    end.

%% Runs the function at each signal to stop. Erlang by itself would stop at once.
%%
%% The launcher passes a signal on through our standard input, and keeps that open as
%% long as it lives. A SIGTERM can also come straight to this process, when somebody
%% stops a whole group of processes.
on_stop_signal(Run) ->
    Old = {erl_signal_handler, []},
    ok = gen_event:swap_handler(erl_signal_server, Old, {?MODULE, Run}),
    case init:get_argument(stopped_by_stdin) of
        {ok, _} -> spawn(fun() -> listen_to_launcher(open_port({fd, 0, 0}, [in, eof]), Run) end);
        error -> none
    end,
    nil.

listen_to_launcher(Input, Run) ->
    receive
        {Input, {data, _}} ->
            Run(),
            listen_to_launcher(Input, Run);
        %% Only a SIGKILL ends the launcher before us.
        {Input, eof} ->
            end_program(1)
    end.

init({Run, _OldState}) -> {ok, Run}.

handle_event(sigterm, Run) ->
    Run(),
    {ok, Run};
%% Other signals do what they always do, such as SIGUSR1, which ends the VM.
handle_event(Signal, Run) ->
    _ = erl_signal_handler:handle_event(Signal, []),
    {ok, Run}.

handle_call(_Request, Run) -> {ok, ok, Run}.

%% Ends the VM after all output is written, but waits at most 5 seconds for one who
%% does not read it.
end_program(Status) ->
    _ = logger_std_h:filesync(default),
    erlang:halt(Status, [{flush, true}, {flush_timeout, 5000}]).

hold_log() ->
    ok = logger:set_primary_config(level, none),
    nil.

%% Takes the levels of `logger`, which has none for `trace`. A message at that level
%% is a `debug` message with a mark, and so is the setting.
open_log(Level, IsTrace) ->
    Format = #{single_line => true, template => [time, " ", {trace, ["trace"], [level]}, ": ", msg, "\n"]},
    ok = logger:remove_handler(default),
    ok = logger:add_handler(default, logger_std_h, #{
        config => #{
            type => {device, spawn(fun pass_to_standard_error/0)},
            %% The limit of 500 messages in a second drops the rest without a word.
            %% Against too many messages at one time the handler has other means, and
            %% logs them.
            burst_limit_enable => false
        },
        formatter => {logger_formatter, Format},
        filter_default => log
    }),
    [ok = logger:add_primary_filter(Name, Filter) || {Name, Filter} <- filters(Level, IsTrace)],
    ok = logger:set_primary_config(level, Level),
    nil.

%% The handler of OTP dies when it cannot write, and the VM with it. So it writes to
%% this process, which never says that. When the reader of standard error has gone,
%% the rest of the log is lost and the service goes on (ruling O70).
pass_to_standard_error() ->
    receive
        {io_request, From, ReplyAs, Request} ->
            _ = io:request(standard_error, Request),
            From ! {io_reply, ReplyAs, ok},
            pass_to_standard_error()
    end.

filters(debug, true) -> [];
filters(debug, false) -> [{trace, {fun drop_trace/2, none}}];
%% OTP reports each start of a process as `info`. That is too much for the default.
filters(_, false) -> [{progress, {fun logger_filters:progress/2, stop}}].

drop_trace(#{meta := #{trace := true}}, _) -> stop;
drop_trace(_, _) -> ignore.

log(Level, Message) ->
    logger:log(Level, "~ts", [Message]),
    nil.

%% Makes the message only if it will be logged.
log_lazily(IsTrace, Make) ->
    Meta = case IsTrace of
        true -> #{trace => true};
        false -> #{}
    end,
    logger:log(debug, fun(_) -> {"~ts", [Make()]} end, [], Meta),
    nil.
