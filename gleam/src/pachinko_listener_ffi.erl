%% The adapter between Gleam and the HTTP server cowboy: it opens the listener and
%% passes requests, bodies and replies on. Routes, limits and logs are in Gleam.
-module(pachinko_listener_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-behaviour(cowboy_middleware).
-export([start_link/5, port/1, execute/2, has_body/1, read_body/3]).

%% Starts the listener as a child of the calling supervisor. Started with
%% cowboy:start_clear it would be a child of ranch, and outlive our supervisor.
start_link(Name, Host, Port, Handle, LogCrash) ->
    case inet:parse_strict_address(binary_to_list(Host)) of
        {ok, Address} -> listen(Name, Address, Port, #{handle => Handle, log_crash => LogCrash});
        {error, Reason} -> {error, {listen_error, cause(Reason)}}
    end.

listen(Name, Address, Port, Environment) ->
    Transport = #{
        socket_opts => [{ip, Address}, {port, Port}],
        connection_type => supervisor,
        %% Connection supervisors stop one after another.
        num_conns_sups => 1,
        %% What a connection has to close when the listener stops. An idle one would
        %% otherwise take the whole linger below.
        shutdown => 500,
        %% docs/explanation/security-model.md leaves a cap to what stands in front.
        max_connections => infinity
    },
    Protocol = #{
        connection_type => supervisor,
        protocols => [http],
        %% How long a connection that closes after an early reply goes on reading. A
        %% client that still sends its body would lose the reply by a reset.
        linger_timeout => 2000,
        %% While a request runs, --request-timeout-ms is its only bound. These two
        %% would cut off a request that waits long for the board.
        idle_timeout => infinity,
        inactivity_timeout => infinity,
        middlewares => [?MODULE],
        stream_handlers => [pachinko_stream_ffi, cowboy_stream_h],
        env => Environment
    },
    #{start := {Module, Function, Arguments}} =
        ranch:child_spec(Name, pachinko_transport_ffi, Transport, cowboy_clear, Protocol),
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

port(Name) -> ranch:get_port(Name).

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
            Reply = close_open_ended(Request, maps:from_list(ReplyHeaders)),
            cowboy_req:reply(Status, Reply, Body, Request);
        hang_up ->
            hang_up(Request)
    end.

%% cowboy may wait for more of such a body after the reply, and sets no limit to that:
%% for the end of the trailer of a chunked one, or for bytes after a length of `00`.
close_open_ended(#{has_body := true, body_length := Length}, Headers) when Length =:= undefined; Length =:= 0 ->
    Headers#{<<"connection">> => <<"close">>};
close_open_ended(_Request, Headers) ->
    Headers.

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
        %% cowboy would wait for the end of a length that is written as `00`.
        0 -> {ok, <<>>};
        Length when is_integer(Length), Length > MaxBytes -> {error, too_large};
        _ -> read_at_most(Request, MaxBytes, WithinMs)
    end.

read_at_most(Request, MaxBytes, WithinMs) ->
    %% cowboy answers at the end of the body, or when it has `length` bytes, or
    %% when the period is over.
    Options = #{
        length => MaxBytes + 1,
        %% 49 days, the longest time that Erlang's timers take everywhere.
        period => max(0, min(WithinMs, 16#ffffffff)),
        timeout => infinity
    },
    case cowboy_req:read_body(Request, Options) of
        {_, Body, _} when byte_size(Body) > MaxBytes -> {error, too_large};
        {ok, Body, _} -> {ok, Body};
        {more, _, _} -> {error, too_slow}
    end.
