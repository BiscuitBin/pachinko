%% The adapter between Gleam and the HTTP server cowboy: it opens the listener and
%% passes requests and replies on. Routes and rules are in Gleam.
-module(pachinko_listener_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-behaviour(cowboy_middleware).
-export([start_link/4, port/1, execute/2]).

%% Starts the listener as a child of the calling supervisor. Started with
%% cowboy:start_clear it would be a child of ranch, and outlive our supervisor.
start_link(Name, Host, Port, Handle) ->
    {ok, Address} = inet:parse_address(binary_to_list(Host)),
    Transport = #{
        socket_opts => [{ip, Address}, {port, Port}],
        connection_type => supervisor,
        %% Connection supervisors stop one after another. With one of them, and a
        %% short linger for each connection, a shutdown keeps to its time.
        num_conns_sups => 1
    },
    Protocol = #{
        connection_type => supervisor,
        protocols => [http],
        linger_timeout => 200,
        middlewares => [?MODULE],
        stream_handlers => [pachinko_stream_ffi, cowboy_stream_h],
        env => #{handle => Handle}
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
cause({listen_error, _, Reason}) -> atom_to_binary(Reason);
cause(Error) -> iolist_to_binary(io_lib:format("~0p", [Error])).

port(Name) -> ranch:get_port(Name).

%% cowboy calls this in a process of its own for each request. The path is as it
%% came, neither decoded nor cleaned, and without the query.
execute(Request, #{handle := Handle} = Environment) ->
    Headers = maps:to_list(cowboy_req:headers(Request)),
    {response, Status, ReplyHeaders, Body} =
        Handle({request, cowboy_req:method(Request), cowboy_req:path(Request), Headers}),
    {ok, cowboy_req:reply(Status, maps:from_list(ReplyHeaders), Body, Request), Environment}.
