-module(pachinko_test_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-export([ask/2, no_listener_left/0]).

%% Sends one raw request to a loopback port, and returns the status, the headers
%% and the body of the reply: whatever comes until the server closes. The header
%% names are in lower case and sorted, and the date is left out.
ask(Port, Request) ->
    {ok, Socket} = gen_tcp:connect({127, 0, 0, 1}, Port, [binary, {active, false}, {packet, http_bin}], 5000),
    ok = gen_tcp:send(Socket, Request),
    {ok, {http_response, {1, 1}, Status, _Phrase}} = gen_tcp:recv(Socket, 0, 5000),
    Headers = headers(Socket),
    ok = inet:setopts(Socket, [{packet, raw}]),
    {Status, lists:sort(Headers), rest(Socket)}.

headers(Socket) ->
    case gen_tcp:recv(Socket, 0, 5000) of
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

%% ranch clears its table a moment after a listener has stopped.
no_listener_left() -> no_listener_left(100).

no_listener_left(0) ->
    false;
no_listener_left(Tries) ->
    case ets:tab2list(ranch_server) of
        [] -> true;
        _ -> timer:sleep(10), no_listener_left(Tries - 1)
    end.
