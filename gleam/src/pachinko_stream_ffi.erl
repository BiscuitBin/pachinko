%% Stands between cowboy and each request. It tells when a request begins and when
%% its reply has been sent.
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

%% All of this runs in the process of the connection.
init(Stream, Request, #{env := #{on_activity := OnActivity}} = Options) ->
    OnActivity({request_began, self()}),
    change(OnActivity, cowboy_stream:init(Stream, Request, Options)).

data(Stream, IsLast, Data, {OnActivity, Next}) ->
    change(OnActivity, cowboy_stream:data(Stream, IsLast, Data, Next)).

info(Stream, Message, {OnActivity, Next}) ->
    change(OnActivity, cowboy_stream:info(Stream, Message, Next)).

terminate(Stream, Reason, {OnActivity, Next}) ->
    OnActivity({request_ended, self()}),
    cowboy_stream:terminate(Stream, Reason, Next).

%% A request that cowboy cannot parse never reaches our code, and the body of its
%% reply stays empty.
early_error(Stream, Reason, Request, Reply, Options) ->
    hide_server(hide_failure(cowboy_stream:early_error(Stream, Reason, Request, Reply, Options))).

change(OnActivity, {Commands, Next}) ->
    {[change_command(Command) || Command <- Commands], {OnActivity, Next}}.

%% cowboy could not decode the chunked body of a request that is running.
change_command({response, 400, _, <<>>}) ->
    reply(response, 400, <<"{\"error\":\"bad_request\",\"message\":\"the chunked body is broken\"}">>);
%% Follows the reply to a crash. cowboy would keep the connection open until its
%% next timeout, although the reply says that it closes.
change_command({internal_error, _, _}) ->
    stop;
change_command(Command) ->
    hide_server(hide_failure(Command)).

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
