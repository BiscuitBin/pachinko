%% What the owner of the board needs of Erlang and cannot say in Gleam.
-module(pachinko_owner_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-export([
    random_bytes/1, is_withdrawn/2, contain/1, fail/1, failure/1, when_running/2, stop_supervisor/1, log_error/1
]).

random_bytes(Count) ->
    try
        {ok, crypto:strong_rand_bytes(Count)}
    catch
        error:_ -> {error, nil}
    end.

%% Takes this one message from a Subject of gleam/erlang/process, whose own receive
%% takes whichever comes first.
is_withdrawn({subject, _Owner, Tag}, Ticket) ->
    receive
        {Tag, Ticket} -> true
    after 0 -> false
    end.

%% Runs the function. If it fails, the process ends with a text that names the
%% failure and holds no value: a value can hold a payload, and OTP logs the reason
%% (ruling O40).
contain(Run) ->
    try
        Run()
    catch
        exit:shutdown -> exit(shutdown);
        exit:{shutdown, {failed, Cause}} -> fail(Cause);
        _:Reason:Stack -> fail(describe(Reason, Stack))
    end.

%% OTP logs the inbox of a process that fails, unless the reason is a `shutdown`. A
%% supervisor restarts a permanent child for any reason.
fail(Cause) -> exit({shutdown, {failed, Cause}}).

describe(#{gleam_error := Kind, module := Module, line := Line}, _Stack) ->
    text("~s in ~ts, line ~b", [Kind, Module, Line]);
describe(Reason, [{Module, Function, Arity, _} | _]) when is_integer(Arity) ->
    text("~ts in ~ts:~ts/~b", [name(Reason), Module, Function, Arity]);
describe(Reason, [{Module, Function, Arguments, _} | _]) ->
    text("~ts in ~ts:~ts/~b", [name(Reason), Module, Function, length(Arguments)]);
describe(Reason, _Stack) ->
    name(Reason).

name(Reason) when is_atom(Reason) -> atom_to_binary(Reason);
name(Reason) when is_tuple(Reason), is_atom(element(1, Reason)) -> atom_to_binary(element(1, Reason));
name(_) -> <<"an error">>.

text(Format, Arguments) -> unicode:characters_to_binary(io_lib:format(Format, Arguments)).

%% Names why a process failed, if it did: a supervisor ends its children with
%% `shutdown`. Takes the ExitReason of gleam/erlang/process.
failure(normal) -> {error, nil};
failure(killed) -> {ok, <<"killed">>};
failure({abnormal, shutdown}) -> {error, nil};
failure({abnormal, {shutdown, {failed, Cause}}}) -> {ok, Cause};
failure({abnormal, {Reason, [_ | _] = Stack}}) -> {ok, describe(Reason, Stack)};
failure({abnormal, Reason}) -> {ok, name(Reason)}.

%% Runs the function in a process of its own, once the supervisor answers. If the
%% supervisor is stopping, the call ends that process, and nothing logs it.
when_running(Supervisor, Run) ->
    spawn(fun() ->
        supervisor:count_children(Supervisor),
        Run()
    end),
    nil.

%% Returns when the supervisor and its children have ended, which they may have
%% done already.
stop_supervisor(Pid) ->
    try
        gen_server:stop(Pid)
    catch
        exit:_ -> ok
    end,
    nil.

log_error(Message) ->
    logger:error("~ts", [Message]),
    nil.
