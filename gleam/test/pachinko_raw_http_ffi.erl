%% A client that sends whatever bytes a test wants, in the pieces that it wants.
-module(pachinko_raw_http_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-export([connect/1, send/2, receive_reply/1, rest/1, arrived/1, wait_for_last/1, close/1, reset/1, connections/1, listener_name/1, max_connections/1]).

connect(Port) ->
    {ok, Socket} = gen_tcp:connect({127, 0, 0, 1}, Port, [binary, {active, false}, {nodelay, true}], 30000),
    Socket.

%% The server may have closed the connection already.
send(Socket, Data) ->
    _ = gen_tcp:send(Socket, Data),
    nil.

%% The status, the headers and the body of the next reply. The header names are in
%% lower case and sorted, and the date is left out.
receive_reply(Socket) ->
    ok = inet:setopts(Socket, [{packet, http_bin}]),
    {ok, {http_response, {1, 1}, Status, _Phrase}} = gen_tcp:recv(Socket, 0, 30000),
    Headers = lists:sort(headers(Socket)),
    ok = inet:setopts(Socket, [{packet, raw}]),
    {Status, Headers, body(Socket, proplists:get_value(<<"content-length">>, Headers, <<"0">>))}.

headers(Socket) ->
    case gen_tcp:recv(Socket, 0, 30000) of
        {ok, {http_header, _, 'Date', _, _}} -> headers(Socket);
        {ok, {http_header, _, Name, _, Value}} -> [{lower(Name), Value} | headers(Socket)];
        {ok, http_eoh} -> []
    end.

lower(Name) when is_atom(Name) -> lower(atom_to_binary(Name));
lower(Name) -> string:lowercase(Name).

body(_Socket, <<"0">>) ->
    <<>>;
body(Socket, Length) ->
    {ok, Body} = gen_tcp:recv(Socket, binary_to_integer(Length), 30000),
    Body.

%% All that still comes until the server closes the connection. It fails if that
%% takes 2 seconds: cowboy closes an idle connection after 5.
rest(Socket) ->
    case gen_tcp:recv(Socket, 0, 2000) of
        {ok, Data} -> <<Data/binary, (rest(Socket))/binary>>;
        {error, Reason} when Reason =:= closed; Reason =:= econnreset -> <<>>
    end.

%% What has come so far, without a wait. After a server has cut a connection, the client
%% may never see the end: macOS drops the reset if the client's buffer is full.
arrived(Socket) ->
    case gen_tcp:recv(Socket, 0, 0) of
        {ok, Data} -> <<Data/binary, (arrived(Socket))/binary>>;
        {error, Reason} when Reason =:= timeout; Reason =:= closed; Reason =:= econnreset -> <<>>
    end.

%% Waits until the server sends no more, and leaves our side open. After a reply that
%% closes the connection, cowboy says so when it has told the service that the request
%% has ended.
wait_for_last(Socket) ->
    ok = inet:setopts(Socket, [{exit_on_close, false}]),
    {error, Reason} = gen_tcp:recv(Socket, 0, 30000),
    true = Reason =/= timeout,
    nil.

close(Socket) ->
    ok = gen_tcp:close(Socket),
    nil.

%% Ends the connection with a reset, as a client that crashes may do.
reset(Socket) ->
    ok = inet:setopts(Socket, [{linger, {true, 0}}]),
    close(Socket).

%% How many connections the listener on this port has open.
connections(Port) ->
    {_Name, #{active_connections := Count}} = listener(Port),
    Count.

%% The name under which ranch knows the listener on this port.
listener_name(Port) ->
    {Name, _Info} = listener(Port),
    Name.

max_connections(Port) ->
    {_Name, #{max_connections := Max}} = listener(Port),
    atom_to_binary(Max).

listener(Port) ->
    %% Answers when ranch has cleared up after listeners that have ended.
    _ = sys:get_state(ranch_server),
    [Listener] = [{Name, Info} || {Name, #{port := P} = Info} <- maps:to_list(ranch:info()), P =:= Port],
    Listener.
