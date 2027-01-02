%% The adapter between Gleam and the HTTP server cowboy: it opens the listener and
%% passes requests, bodies and replies on. Routes, limits and logs are in Gleam.
-module(pachinko_listener_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-compile({no_auto_import, [error/2]}).
-behaviour(cowboy_middleware).
-export([start_link/6, port/1, suspend/1, terminate/4, execute/2, has_body/1, read_body/3]).
-export([error/2, warning/2]).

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
        %% A client that stops reading its reply is cut after 30 seconds. ranch would do
        %% so by itself, and without it such a connection would stay for ever.
        socket_opts => [{ip, Address}, {port, Port}, {send_timeout, 30000}, {send_timeout_close, true}],
        logger => ?MODULE,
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

%% What ranch logs comes through these two. The service kills a connection to close it
%% without a reply, which is no error, and logs the cause itself.
error(_Format, [_Name, _Protocol, _Pid, killed]) -> ok;
error(Format, Arguments) -> logger:error(Format, Arguments).

warning(Format, Arguments) -> logger:warning(Format, Arguments).

port(Name) -> ranch:get_port(Name).

suspend(Name) ->
    while_listening(fun() -> ranch:suspend_listener(Name) end, ok),
    nil.

%% Returns whether each reply was sent before the time was over.
terminate(Name, Pid, Supervisor, WithinMs) ->
    DeadlineMs = erlang:monotonic_time(millisecond) + WithinMs,
    WasEnough = while_listening(fun() -> close_connections(Name, DeadlineMs) end, true),
    while_listening(
        fun() ->
            {Id, Pid, _, _} = lists:keyfind(Pid, 2, supervisor:which_children(Supervisor)),
            supervisor:terminate_child(Supervisor, Id)
        end,
        ok
    ),
    WasEnough.

%% cowboy would end a connection without the end of a large reply, and wait for the
%% client of an idle one.
close_connections(Name, DeadlineMs) ->
    Connections = [{Connection, state(Connection)} || Connection <- ranch:procs(Name, connections)],
    IsOver = erlang:monotonic_time(millisecond) >= DeadlineMs,
    [cut(Connection) || {Connection, State} <- Connections, IsOver orelse State =:= idle],
    case [State || {_, State} <- Connections, State =/= idle] of
        [] ->
            true;
        States when IsOver ->
            not lists:member(busy, States);
        _ ->
            timer:sleep(10),
            close_connections(Name, DeadlineMs)
    end.

%% Without the socket option, Erlang would go on sending what it still holds, and the
%% end of the program would wait for that.
cut(Connection) ->
    [inet:setopts(Socket, [{linger, {true, 0}}]) || Socket <- sockets(Connection), is_sending(Socket)],
    exit(Connection, kill).

sockets(Connection) ->
    case process_info(Connection, links) of
        {links, Links} -> lists:filter(fun is_port/1, Links);
        undefined -> []
    end.

%% busy     a process handles a request, or a part of the reply has not been sent
%% closing  the reply has been sent, and cowboy waits for the client to close. It has
%%          set the socket option `linger`
%% waiting  something is in the inbox: a request, a reply, or only the news that the
%%          client has gone. So nobody can say that a reply was cut
%% idle     anything else
state(Connection) ->
    case process_info(Connection, [links, message_queue_len]) of
        [{links, Links}, {message_queue_len, Waiting}] ->
            {Sockets, Processes} = lists:partition(fun is_port/1, Links),
            %% One is the supervisor of the connections.
            IsBusy = length(Processes) > 1 orelse lists:any(fun is_sending/1, Sockets),
            IsClosing = lists:any(fun is_closing/1, Sockets),
            case {IsBusy, IsClosing} of
                {true, _} -> busy;
                {false, true} -> closing;
                {false, false} when Waiting > 0 -> waiting;
                {false, false} -> idle
            end;
        undefined ->
            idle
    end.

is_sending(Socket) ->
    case erlang:port_info(Socket, queue_size) of
        {queue_size, Size} -> Size > 0;
        undefined -> false
    end.

is_closing(Socket) ->
    inet:getopts(Socket, [linger]) =:= {ok, [{linger, {true, 0}}]}.

%% ranch and OTP raise these if the listener, or its supervisor, has just failed.
while_listening(Run, Otherwise) ->
    try
        Run()
    catch
        error:badarg -> Otherwise;
        error:{badmatch, false} -> Otherwise;
        exit:_ -> Otherwise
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
