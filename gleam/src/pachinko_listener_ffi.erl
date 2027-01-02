%% The adapter between Gleam and the HTTP server cowboy: it opens the listener and
%% passes requests, bodies and replies on. Routes, limits and logs are in Gleam.
-module(pachinko_listener_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-compile({no_auto_import, [error/2]}).
-behaviour(cowboy_middleware).
-export([start_link/6, port/1, suspend/1, terminate/4, execute/2, has_body/1, read_body/3]).
-export([error/2, warning/2]).

%% What an idle connection has to close. It needs the linger_timeout below.
-define(closing_ms, 500).

%% Starts the listener as a child of the calling supervisor. Started with
%% cowboy:start_clear it would be a child of ranch, and outlive our supervisor.
start_link(Name, Host, Port, Handle, LogCrash, OnActivity) ->
    Environment = #{handle => Handle, log_crash => LogCrash, on_activity => OnActivity},
    case inet:parse_strict_address(binary_to_list(Host)) of
        {ok, Address} -> listen(Name, Address, Port, Environment);
        {error, Reason} -> {error, {listen_error, cause(Reason)}}
    end.

listen(Name, Address, Port, Environment) ->
    Transport = #{
        socket_opts => [{ip, Address}, {port, Port}],
        logger => ?MODULE,
        connection_type => supervisor,
        %% Connection supervisors stop one after another. With one of them, and a
        %% short linger for each connection, a shutdown keeps to its time.
        num_conns_sups => 1,
        %% terminate/4 sets another.
        shutdown => ?closing_ms
    },
    Protocol = #{
        connection_type => supervisor,
        protocols => [http],
        linger_timeout => 200,
        %% While a request runs, --request-timeout-ms is its only bound. These two
        %% would cut off a request that waits long for the board.
        idle_timeout => infinity,
        inactivity_timeout => infinity,
        middlewares => [?MODULE],
        stream_handlers => [pachinko_stream_ffi, cowboy_stream_h],
        env => Environment
    },
    #{start := {Module, Function, Arguments}} =
        ranch:child_spec(Name, ranch_tcp, Transport, cowboy_clear, Protocol),
    case apply(Module, Function, Arguments) of
        {ok, Pid} -> {ok, Pid};
        {error, Error} -> {error, {listen_error, cause(Error)}}
    end.

%% ranch nests why it could not listen, such as `eaddrinuse`, in the reports of
%% its supervisors.
cause({shutdown, {failed_to_start_child, _, Error}}) -> cause(Error);
cause({listen_error, _, Reason}) -> cause(Reason);
cause(Reason) when is_atom(Reason) -> atom_to_binary(Reason);
cause(Error) -> iolist_to_binary(io_lib:format("~0p", [Error])).

%% What ranch logs comes through these two. The service kills a connection to close it
%% without a reply, which is no error, and logs the cause itself.
error(_Format, [_Name, _Protocol, _Pid, killed]) -> ok;
error(Format, Arguments) -> logger:error(Format, Arguments).

warning(Format, Arguments) -> logger:warning(Format, Arguments).

port(Name) -> ranch:get_port(Name).

suspend(Name) ->
    while_listening(fun() -> ranch:suspend_listener(Name) end).

terminate(Name, Pid, Supervisor, WithinMs) ->
    while_listening(fun() ->
        Transport = ranch:get_transport_options(Name),
        ok = ranch:set_transport_options(Name, Transport#{shutdown => max(?closing_ms, WithinMs)}),
        %% The answer comes after the change has been made.
        ranch:procs(Name, connections)
    end),
    while_listening(fun() ->
        case lists:keyfind(Pid, 2, supervisor:which_children(Supervisor)) of
            {Id, Pid, _, _} -> supervisor:terminate_child(Supervisor, Id);
            false -> ok
        end
    end).

%% ranch and OTP raise these if the listener, or its supervisor, has just failed.
while_listening(Run) ->
    try
        _ = Run(),
        nil
    catch
        error:badarg -> nil;
        exit:_ -> nil
    end.

%% cowboy calls this in a process of its own for each request, and ends that
%% process when the client goes away.
%%
%% A crash must not get past this function: cowboy and OTP would log its reason,
%% which can hold a payload (ruling O40). pachinko_stream_ffi answers it.
execute(Request, #{handle := Handle, log_crash := LogCrash} = Environment) ->
    try
        {ok, answer(Request, Handle), Environment}
    catch
        _:Reason:Stack ->
            {ok, Cause} = pachinko_owner_ffi:failure({abnormal, {Reason, Stack}}),
            LogCrash(Cause),
            exit(shutdown)
    end.

%% The path is as it came, neither decoded nor cleaned, and without the query.
answer(Request, Handle) ->
    Method = cowboy_req:method(Request),
    Headers = maps:to_list(cowboy_req:headers(Request)),
    case Handle({request, Method, cowboy_req:path(Request), Headers, Request}) of
        {reply, {response, Status, ReplyHeaders, Body}} ->
            cowboy_req:reply(Status, maps:from_list(ReplyHeaders), Body, Request);
        hang_up ->
            hang_up(Request)
    end.

%% cowboy makes up a reply for a request that gets none, unless its connection
%% process is killed. This process is linked to that one, and dies with it.
hang_up(Request) ->
    exit(maps:get(pid, Request), kill),
    receive
    after infinity -> ok
    end.

has_body(Request) -> cowboy_req:has_body(Request).

%% With `expect: 100-continue`, cowboy asks the client for the body only when this
%% reads it.
read_body(Request, MaxBytes, WithinMs) ->
    case cowboy_req:body_length(Request) of
        Length when is_integer(Length), Length > MaxBytes -> {error, too_large};
        _ -> read_at_most(Request, MaxBytes, WithinMs)
    end.

read_at_most(Request, MaxBytes, WithinMs) ->
    %% cowboy answers at the end of the body, or when it has `length` bytes, or
    %% when the period is over.
    Options = #{
        length => MaxBytes + 1,
        %% 49 days, the longest time that an Erlang timer takes everywhere.
        period => max(0, min(WithinMs, 16#ffffffff)),
        timeout => infinity
    },
    case cowboy_req:read_body(Request, Options) of
        {_, Body, _} when byte_size(Body) > MaxBytes -> {error, too_large};
        {ok, Body, _} -> {ok, Body};
        {more, _, _} -> {error, too_slow}
    end.
