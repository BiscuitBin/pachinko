%% Stands between cowboy and each request. It tells when a request begins and
%% when it ends.
%%
%% It also changes the replies that cowboy makes up by itself, as Oracle ruling O51
%% says. Such a reply has an empty body, and none of ours with the same status has.
%%
%% Nothing is logged here. Each failure behind such a reply is logged where it is
%% found: by pachinko_listener_ffi or by cowboy.
-module(pachinko_stream_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-behaviour(cowboy_stream).
-export([init/3, data/4, info/3, terminate/3, early_error/5]).

%% The state is the function to tell, how far the body of the request is, and the state
%% of the next handler:
%%
%%   unread  -- our code reads it --> reading -- its end is here --> read
%%   unread  -- its end is here -->  arrived -- our code reads it --> read
%%
%% All of this runs in the process of the connection.
init(Stream, Request, #{env := #{on_activity := OnActivity}} = Options) ->
    #{method := Method, path := Path} = Request,
    OnActivity({request_began, self(), Method, Path}),
    change(OnActivity, unread, cowboy_stream:init(Stream, Request, Options)).

data(Stream, IsLast, Data, {OnActivity, Body, Next}) ->
    change(OnActivity, after_data(IsLast, Body), cowboy_stream:data(Stream, IsLast, Data, Next)).

info(Stream, Message, {OnActivity, Body, Next}) ->
    change(OnActivity, after_message(Message, Body), cowboy_stream:info(Stream, Message, Next)).

terminate(Stream, Reason, {OnActivity, _Body, Next}) ->
    OnActivity({request_ended, self()}),
    cowboy_stream:terminate(Stream, Reason, Next).

after_data(fin, unread) -> arrived;
after_data(fin, reading) -> read;
after_data(_, Body) -> Body.

%% cowboy_req:read_body/2 sends this message.
after_message({read_body, _, _, _, _}, unread) -> reading;
after_message({read_body, _, _, _, _}, arrived) -> read;
after_message(_, Body) -> Body.

%% A request that cowboy cannot parse never reaches our code, and the body of its
%% reply stays empty.
early_error(Stream, Reason, Request, Reply, Options) ->
    hide_server(hide_failure(cowboy_stream:early_error(Stream, Reason, Request, Reply, Options))).

change(OnActivity, Body, {Commands, Next}) ->
    Changed = lists:flatmap(fun(Command) -> change_command(Command, Body) end, Commands),
    {Changed, {OnActivity, Body, Next}}.

%% cowboy cannot decode what is left of a chunked body, and closes the connection.
change_command({response, 400, Headers, <<>>}, Body) ->
    case Body of
        reading -> [reply(response, 400, <<"{\"error\":\"bad_request\",\"message\":\"the chunked body is broken\"}">>)];
        %% What is broken is the trailer. The request may have been applied, so no
        %% answer may call it refused.
        read -> [];
        _ -> [{response, 400, Headers#{<<"connection">> => <<"close">>}, <<>>}]
    end;
%% Follows the reply to a crash. cowboy would keep the connection open until its
%% next timeout, although the reply says that it closes.
change_command({internal_error, _, _}, _Body) ->
    [stop];
%% A trailer may still come after the reply, and no longer than this.
change_command({response, _, _, _} = Command, _Body) ->
    [{set_options, #{idle_timeout => 1000}}, hide_server(hide_failure(Command))];
change_command(Command, _Body) ->
    [hide_server(hide_failure(Command))].

%% No route answers 500 (docs/reference/http-api.md, "Error codes"). 501 and 505
%% say that the client asks for another HTTP than we speak.
hide_failure({Kind, Status, _, <<>>}) when Status >= 500, Status =/= 501, Status =/= 505 ->
    reply(Kind, 503, <<"{\"error\":\"not_ready\",\"message\":\"internal error\"}">>);
hide_failure(Command) ->
    Command.

hide_server({Kind, Status, Headers, Body}) when is_map(Headers) ->
    {Kind, Status, maps:remove(<<"server">>, Headers), Body};
hide_server(Command) ->
    Command.

reply(Kind, Status, Body) ->
    Headers = #{
        <<"connection">> => <<"close">>,
        <<"content-length">> => integer_to_binary(byte_size(Body)),
        <<"content-type">> => <<"application/json">>
    },
    {Kind, Status, Headers, Body}.
