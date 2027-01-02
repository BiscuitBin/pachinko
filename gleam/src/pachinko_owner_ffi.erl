%% What the owner of the board needs of Erlang and cannot say in Gleam.
-module(pachinko_owner_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-export([random_bytes/1, stop_supervisor/1, failure/1, log_error/1]).

random_bytes(Count) ->
    try
        {ok, crypto:strong_rand_bytes(Count)}
    catch
        error:_ -> {error, nil}
    end.

%% Returns when the supervisor and its children have ended, which they may have
%% done already.
stop_supervisor(Pid) ->
    try
        gen_server:stop(Pid)
    catch
        exit:_ -> ok
    end,
    nil.

%% Names why a process failed, if it did: a supervisor ends its children with
%% `shutdown`. The values inside a reason are left out, because they can hold a
%% payload (ruling O40).
failure(normal) -> {error, nil};
failure(shutdown) -> {error, nil};
failure({abnormal, Reason}) -> failure(Reason);
failure({#{gleam_error := Kind, module := Module, line := Line}, _Stack}) ->
    {ok, iolist_to_binary(io_lib:format("~s in ~ts, line ~b", [Kind, Module, Line]))};
failure(Reason) when is_atom(Reason) -> {ok, atom_to_binary(Reason)};
failure(Reason) when is_tuple(Reason), tuple_size(Reason) > 0 -> failure(element(1, Reason));
failure(_) -> {ok, <<"an error">>}.

log_error(Message) ->
    logger:error("~ts", [Message]),
    nil.
