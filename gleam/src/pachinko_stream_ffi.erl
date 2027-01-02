%% Changes the replies that cowboy makes up by itself: none names the server, and
%% a crash while a request is handled answers 503, because no route answers 500
%% (docs/reference/http-api.md, "Error codes"; Oracle ruling O51).
-module(pachinko_stream_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-behaviour(cowboy_stream).
-export([init/3, data/4, info/3, terminate/3, early_error/5]).

init(Stream, Request, Options) -> change(cowboy_stream:init(Stream, Request, Options)).
data(Stream, IsLast, Data, Next) -> change(cowboy_stream:data(Stream, IsLast, Data, Next)).
info(Stream, Message, Next) -> change(cowboy_stream:info(Stream, Message, Next)).
terminate(Stream, Reason, Next) -> cowboy_stream:terminate(Stream, Reason, Next).

%% A request that cowboy cannot parse. It answers with an empty body.
early_error(Stream, Reason, Request, Reply, Options) ->
    change_command(cowboy_stream:early_error(Stream, Reason, Request, Reply, Options)).

change({Commands, Next}) -> {[change_command(Command) || Command <- Commands], Next}.

change_command({Kind, 500, _, _}) when Kind =:= error_response; Kind =:= response ->
    Body = <<"{\"error\":\"not_ready\",\"message\":\"internal error\"}">>,
    Headers = #{
        <<"connection">> => <<"close">>,
        <<"content-length">> => integer_to_binary(byte_size(Body)),
        <<"content-type">> => <<"application/json">>
    },
    {Kind, 503, Headers, Body};
%% Follows the reply to a crash. cowboy would keep the connection open until its
%% next timeout, although the reply says that it closes.
change_command({internal_error, _, _}) ->
    stop;
change_command({response, Status, Headers, Body}) ->
    {response, Status, maps:remove(<<"server">>, Headers), Body};
change_command(Command) ->
    Command.
