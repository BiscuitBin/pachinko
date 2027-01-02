%% Runs the program as a process of the system, and reads what it leaves behind.
%%
%% A keeper process owns each program. When the test ends in any way, the keeper
%% kills its program, by the process id that it got when it started it.
-module(pachinko_serve_test_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-export([start/2, output/1, error_output/1, signal/2, signal_vm/2, vm_is_alive/1, wait/2, can_connect/1, supervisors/1, next_port/1, receive_text/2]).

-define(launcher, "scripts/run_gleam_serve.sh").

%% The program runs in an empty folder of its own. Its output goes to files beside
%% that, because a port cannot tell the two streams apart.
start(Arguments, Environment) ->
    Number = integer_to_list(erlang:unique_integer([positive])),
    Folder = filename:join([filename:absname("build"), "serve_test", os:getpid() ++ "-" ++ Number]),
    ok = filelib:ensure_path(filename:join(Folder, "cwd")),
    Owner = self(),
    Start = make_ref(),
    Keeper = spawn(fun() ->
        monitor(process, Owner),
        Port = open(Folder, Arguments, Environment),
        {os_pid, Pid} = erlang:port_info(Port, os_pid),
        Owner ! {Start, Pid},
        keep(Port, Pid)
    end),
    receive
        {Start, Pid} -> {program, Keeper, Pid, Folder}
    after 5000 -> error(program_does_not_start)
    end.

open(Folder, Arguments, Environment) ->
    Script = "out=$1 err=$2; shift 2; exec \"$@\" >\"$out\" 2>\"$err\"",
    Files = [filename:join(Folder, "out"), filename:join(Folder, "err")],
    Launcher = filename:join(filename:dirname(filename:absname("")), ?launcher),
    open_port({spawn_executable, "/bin/sh"}, [
        {args, ["-c", Script, "sh"] ++ Files ++ [Launcher | Arguments]},
        {cd, filename:join(Folder, "cwd")},
        {env, [{binary_to_list(Name), binary_to_list(Value)} || {Name, Value} <- Environment]},
        exit_status
    ]).

keep(Port, Pid) ->
    receive
        {Port, {exit_status, Status}} -> keep_status(Status);
        {signal, Name, From, Reply} ->
            kill(Name, Pid),
            From ! Reply,
            keep(Port, Pid);
        {'DOWN', _, process, _, _} -> kill("KILL", Pid)
    end.

%% The process id belongs to nobody now, or soon to somebody else.
keep_status(Status) ->
    receive
        {wait, From, Reply} -> From ! {Reply, Status}, keep_status(Status);
        {signal, _, From, Reply} -> From ! Reply, keep_status(Status);
        {'DOWN', _, process, _, _} -> ok
    end.

kill(Name, Pid) ->
    os:cmd("kill -" ++ Name ++ " " ++ integer_to_list(Pid)).

output({program, _, _, Folder}) -> read(Folder, "out").
error_output({program, _, _, Folder}) -> read(Folder, "err").

read(Folder, Name) ->
    case file:read_file(filename:join(Folder, Name)) of
        {ok, Text} -> Text;
        {error, enoent} -> <<>>
    end.

%% Returns when the signal has been sent.
signal({program, Keeper, _, _}, Name) ->
    Reply = make_ref(),
    Keeper ! {signal, binary_to_list(Name), self(), Reply},
    receive
        Reply -> nil
    after 5000 -> error(no_keeper)
    end.

%% The Erlang VM is the one child of the launcher.
vm(Launcher) ->
    Lines = string:lexemes(os:cmd("ps -axo pid=,ppid="), "\n"),
    Parent = integer_to_list(Launcher),
    [Pid] = [Pid || Line <- Lines, [Pid, P] <- [string:lexemes(Line, " ")], P =:= Parent],
    Pid.

signal_vm({program, _, Launcher, _}, Name) ->
    Pid = vm(Launcher),
    _ = os:cmd("kill -" ++ binary_to_list(Name) ++ " " ++ Pid),
    list_to_integer(Pid).

vm_is_alive(Pid) ->
    os:cmd("kill -0 " ++ integer_to_list(Pid) ++ " 2>/dev/null && echo yes") =:= "yes\n".

%% The exit status, the two outputs, and the files that the program left in its
%% folder.
wait({program, Keeper, _, Folder}, Within) ->
    Reply = make_ref(),
    Keeper ! {wait, self(), Reply},
    receive
        {Reply, Status} ->
            {ok, Files} = file:list_dir(filename:join(Folder, "cwd")),
            Ended = {ended, Status, read(Folder, "out"), read(Folder, "err"), [list_to_binary(F) || F <- Files]},
            ok = file:del_dir_r(Folder),
            Ended
    after Within -> error({still_runs, read(Folder, "err")})
    end.

receive_text(Socket, Bytes) ->
    {ok, Text} = gen_tcp:recv(Socket, Bytes, 5000),
    Text.

can_connect(Port) ->
    case gen_tcp:connect({127, 0, 0, 1}, Port, [], 5000) of
        {ok, Socket} -> gen_tcp:close(Socket), true;
        {error, econnrefused} -> false
    end.

supervisors(Port) ->
    [Pid] = [Pid || {P, Pid} <- listeners(), P =:= Port],
    {dictionary, Dictionary} = process_info(Pid, dictionary),
    [Child, Root | _] = proplists:get_value('$ancestors', Dictionary),
    [Child, Root].

next_port(Old) -> next_port(Old, 500).

next_port(Old, Tries) when Tries > 0 ->
    case [Port || {Port, _} <- listeners(), Port =/= Old] of
        [Port] -> Port;
        [] -> timer:sleep(10), next_port(Old, Tries - 1)
    end.

%% Only the tests of one module run at a time, and each stops its service. ranch
%% fails to answer while a listener comes or goes.
listeners() ->
    try
        [{Port, Pid} || #{port := Port, pid := Pid, status := running} <- maps:values(ranch:info())]
    catch
        _:_ -> []
    end.
