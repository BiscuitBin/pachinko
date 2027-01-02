-module(pachinko_test_ffi).
-export([ask/2]).

%% Sends one raw request to a loopback port, and returns the status, the content
%% type and the body of the reply. It reads the body by its content-length,
%% because mist 6.0.3 keeps the connection open even if the request asks it to
%% close.
ask(Port, Request) ->
    {ok, Socket} = gen_tcp:connect({127, 0, 0, 1}, Port, [binary, {active, false}, {packet, http_bin}], 5000),
    ok = gen_tcp:send(Socket, Request),
    {ok, {http_response, {1, 1}, Status, _Phrase}} = gen_tcp:recv(Socket, 0, 5000),
    Headers = headers(Socket),
    ok = inet:setopts(Socket, [{packet, raw}]),
    Body = body(Socket, binary_to_integer(maps:get('Content-Length', Headers))),
    ok = gen_tcp:close(Socket),
    {Status, maps:get('Content-Type', Headers, <<>>), Body}.

headers(Socket) ->
    case gen_tcp:recv(Socket, 0, 5000) of
        {ok, {http_header, _, Name, _, Value}} -> (headers(Socket))#{Name => Value};
        {ok, http_eoh} -> #{}
    end.

%% For a length of 0, `gen_tcp:recv` would wait for any bytes at all.
body(_Socket, 0) ->
    <<>>;
body(Socket, Length) ->
    {ok, Body} = gen_tcp:recv(Socket, Length, 5000),
    Body.
