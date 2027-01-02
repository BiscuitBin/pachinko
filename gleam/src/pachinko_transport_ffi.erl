%% ranch_tcp, but for one answer of accept/2. On macOS `accept` fails with `einval`
%% if the client has already reset its connection. ranch takes that for the end of the
%% listening socket, and a burst of such clients ends the listener and the service.
-module(pachinko_transport_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-behaviour(ranch_transport).
-export([name/0, secure/0, messages/0, listen/1, accept/2, cleanup/1, format_error/1]).
-export([handshake/2, handshake/3, handshake_continue/2, handshake_continue/3, handshake_cancel/1]).
-export([connect/3, connect/4, recv/3, recv_proxy_header/2, send/2]).
-export([sendfile/2, sendfile/4, sendfile/5]).
-export([setopts/2, getopts/2, getstat/1, getstat/2, controlling_process/2]).
-export([peername/1, sockname/1, shutdown/2, close/1]).

accept(Listening, Timeout) ->
    case ranch_tcp:accept(Listening, Timeout) of
        {error, einval} ->
            case inet:port(Listening) of
                {ok, _} -> {error, econnaborted};
                {error, _} -> {error, einval}
            end;
        Accepted ->
            Accepted
    end.

name() -> ranch_tcp:name().
secure() -> ranch_tcp:secure().
messages() -> ranch_tcp:messages().
listen(Options) -> ranch_tcp:listen(Options).
cleanup(Options) -> ranch_tcp:cleanup(Options).
format_error(Reason) -> ranch_tcp:format_error(Reason).
handshake(Socket, Timeout) -> ranch_tcp:handshake(Socket, Timeout).
handshake(Socket, Options, Timeout) -> ranch_tcp:handshake(Socket, Options, Timeout).
handshake_continue(Socket, Timeout) -> ranch_tcp:handshake_continue(Socket, Timeout).
handshake_continue(Socket, Options, Timeout) -> ranch_tcp:handshake_continue(Socket, Options, Timeout).
handshake_cancel(Socket) -> ranch_tcp:handshake_cancel(Socket).
connect(Host, Port, Options) -> ranch_tcp:connect(Host, Port, Options).
connect(Host, Port, Options, Timeout) -> ranch_tcp:connect(Host, Port, Options, Timeout).
recv(Socket, Length, Timeout) -> ranch_tcp:recv(Socket, Length, Timeout).
recv_proxy_header(Socket, Timeout) -> ranch_tcp:recv_proxy_header(Socket, Timeout).
send(Socket, Data) -> ranch_tcp:send(Socket, Data).
sendfile(Socket, File) -> ranch_tcp:sendfile(Socket, File).
sendfile(Socket, File, Offset, Bytes) -> ranch_tcp:sendfile(Socket, File, Offset, Bytes).
sendfile(Socket, File, Offset, Bytes, Options) -> ranch_tcp:sendfile(Socket, File, Offset, Bytes, Options).
setopts(Socket, Options) -> ranch_tcp:setopts(Socket, Options).
getopts(Socket, Names) -> ranch_tcp:getopts(Socket, Names).
getstat(Socket) -> ranch_tcp:getstat(Socket).
getstat(Socket, Names) -> ranch_tcp:getstat(Socket, Names).
controlling_process(Socket, Pid) -> ranch_tcp:controlling_process(Socket, Pid).
peername(Socket) -> ranch_tcp:peername(Socket).
sockname(Socket) -> ranch_tcp:sockname(Socket).
shutdown(Socket, How) -> ranch_tcp:shutdown(Socket, How).
close(Socket) -> ranch_tcp:close(Socket).
