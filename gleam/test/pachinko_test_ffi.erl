-module(pachinko_test_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-export([ask/2, has_socket/1, listener_rows/0, listener_rows_become/1]).

%% Sends one raw request to a loopback port, and returns the status, the headers
%% and the body of the reply: whatever comes until the server closes. The header
%% names are in lower case and sorted, and the date is left out.
ask(Port, Request) ->
    {ok, Socket} = gen_tcp:connect({127, 0, 0, 1}, Port, [binary, {active, false}, {packet, http_bin}], 30000),
    ok = gen_tcp:send(Socket, Request),
    {ok, {http_response, {1, 1}, Status, _Phrase}} = gen_tcp:recv(Socket, 0, 30000),
    Headers = headers(Socket),
    ok = inet:setopts(Socket, [{packet, raw}]),
    {Status, lists:sort(Headers), rest(Socket)}.

headers(Socket) ->
    case gen_tcp:recv(Socket, 0, 30000) of
        {ok, {http_header, _, 'Date', _, _}} -> headers(Socket);
        {ok, {http_header, _, Name, _, Value}} -> [{lower(Name), Value} | headers(Socket)];
        {ok, http_eoh} -> []
    end.

lower(Name) when is_atom(Name) -> lower(atom_to_binary(Name));
lower(Name) -> string:lowercase(Name).

%% Shorter than the 5 seconds after which cowboy closes an idle connection, so
%% that a reply which promises to close has to keep its word.
rest(Socket) ->
    case gen_tcp:recv(Socket, 0, 2000) of
        {ok, Data} -> <<Data/binary, (rest(Socket))/binary>>;
        {error, closed} -> <<>>
    end.

%% A test that kills a listener leaves rows here for good.
listener_rows() -> lists:sort(ets:tab2list(ranch_server)).

%% ranch clears its table a moment after a listener has stopped.
listener_rows_become(Expected) -> listener_rows_become(Expected, 3000).

listener_rows_become(_Expected, 0) ->
    false;
listener_rows_become(Expected, Tries) ->
    case listener_rows() of
        Expected -> true;
        _ -> timer:sleep(10), listener_rows_become(Expected, Tries - 1)
    end.

has_socket(Port) ->
    Sockets = [P || P <- erlang:ports(), erlang:port_info(P, name) =:= {name, "tcp_inet"}],
    lists:any(fun(Socket) -> inet:port(Socket) =:= {ok, Port} end, Sockets).
