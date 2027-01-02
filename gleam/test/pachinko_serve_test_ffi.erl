%% Runs the program as a process of the system, and reads what it leaves behind.
%%
%% A keeper process owns each program, and ends with the test. The input of the
%% program then ends, and a watcher beside it kills it. So no program outlives the
%% test runner either, however that ends.
-module(pachinko_serve_test_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-export([start/2, start_copy/3, start_with_file/3, vm_command/1, start_with_reader/1, close_reader/1, output/1, error_output/1, signal/2, signal_vm/2, vm_is_alive/1, wait/2, can_connect/1, supervisors/1, next_port/1, receive_text/2]).

-define(launcher, "scripts/run_gleam_serve.sh").

%% The program runs in an empty folder of its own. Its output goes to files beside
%% that, because a port cannot tell the two streams apart.
start(Arguments, Environment) ->
    Folder = folder(),
    start(Folder, filename:join(Folder, "cwd"), launcher(), Arguments, Environment).

launcher() -> filename:join(filename:dirname(filename:absname("")), ?launcher).

folder() ->
    Number = integer_to_list(erlang:unique_integer([positive])),
    Folder = filename:join([filename:absname("build"), "serve_test", os:getpid() ++ "-" ++ Number]),
    ok = filelib:ensure_path(filename:join(Folder, "cwd")),
    Folder.

%% Starts a copy of the launcher in a tree that holds only this folder beside it, and
%% by its relative name.
start_copy(Arguments, Environment, Beside) ->
    Folder = folder(),
    ok = filelib:ensure_path(filename:join(Folder, Beside)),
    Copy = filename:join(Folder, ?launcher),
    ok = filelib:ensure_dir(Copy),
    {ok, _} = file:copy(launcher(), Copy),
    ok = file:change_mode(Copy, 8#755),
    start(Folder, Folder, ?launcher, Arguments, Environment).

start_with_file(Arguments, Name, Text) ->
    Folder = folder(),
    ok = file:write_file(filename:join(Folder, Name), Text),
    Home = filename:join(Folder, "cwd"),
    start(Folder, Home, launcher(), Arguments, [{<<"HOME">>, list_to_binary(Home)}]).

%% Starts the program with a pipe for its log, and returns the reading end too.
start_with_reader(Arguments) ->
    Folder = folder(),
    Pipe = filename:join(Folder, "err"),
    [] = os:cmd("mkfifo " ++ Pipe),
    Program = start(Folder, filename:join(Folder, "cwd"), launcher(), Arguments, []),
    %% Waits for the other end.
    {ok, Reader} = file:open(Pipe, [read, raw]),
    ok = file:delete(Pipe),
    {Program, Reader}.

close_reader(Reader) ->
    ok = file:close(Reader),
    nil.

start(Folder, Cwd, Launcher, Arguments, Environment) ->
    Owner = self(),
    Start = make_ref(),
    Keeper = spawn(fun() ->
        monitor(process, Owner),
        Port = open(Folder, Cwd, Launcher, Arguments, Environment),
        {os_pid, Pid} = erlang:port_info(Port, os_pid),
        Owner ! {Start, Pid},
        keep(Port, Pid)
    end),
    receive
        {Start, Pid} -> {program, Keeper, Pid, Folder}
    after 5000 -> error(program_does_not_start)
    end.

open(Folder, Cwd, Launcher, Arguments, Environment) ->
    %% The program takes the place of this shell, and so its process id. The watcher
    %% is its child until it ends. After that the id may belong to somebody else.
    Script =
        "out=$1 err=$2; shift 2; exec 5<&0\n"
        "{\n"
        "  while read -r _; do :; done\n"
        "  watcher=$(exec sh -c 'echo $PPID')\n"
        "  parent=$(ps -o ppid= -p \"$watcher\" | tr -d ' ')\n"
        "  [ \"$parent\" != \"$$\" ] || kill -KILL \"$$\"\n"
        "} <&5 >/dev/null 2>&1 &\n"
        "exec \"$@\" </dev/null 5<&- >\"$out\" 2>\"$err\"",
    Files = [filename:join(Folder, "out"), filename:join(Folder, "err")],
    open_port({spawn_executable, "/bin/sh"}, [
        {args, ["-c", Script, "sh"] ++ Files ++ [Launcher | Arguments]},
        {cd, Cwd},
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
        {'DOWN', _, process, _, _} -> ok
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

vm(Launcher) ->
    Lines = string:lexemes(os:cmd("ps -axwwo pid=,ppid=,command="), "\n"),
    Parent = integer_to_list(Launcher),
    [Vm] = [{Pid, lists:join(" ", [Command | Rest])} || Line <- Lines,
        [Pid, P, Command | Rest] <- [string:lexemes(Line, " ")],
        P =:= Parent, filename:basename(Command) =:= "beam.smp"],
    Vm.

vm_command({program, _, Launcher, _}) ->
    {_, Command} = vm(Launcher),
    unicode:characters_to_binary(Command).

signal_vm({program, _, Launcher, _}, Name) ->
    {Pid, _} = vm(Launcher),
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
