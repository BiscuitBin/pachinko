%% Runs the program as a process of the system, and reads what it leaves behind.
%%
%% A keeper process owns each program, and ends with the test. The input of the
%% program then ends, and a watcher beside it kills it. So no program outlives the
%% test runner either, however that ends.
-module(pachinko_serve_test_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-export([start/2, start_unbuilt/1, start_without_erlang/1, start_held/2, is_held/1, release/1]).
-export([start_with_file/3, vm_command/1, start_with_reader/1, close_reader/1]).
-export([ output/1, error_output/1, signal/2, signal_vm/2, vm_is_alive/1, wait/2, can_connect/1, supervisors/1, next_port/1]).
-export([next_listener_is_shut/2, receive_text/2, capture_warnings/1, hold_connection/1, wait_for_inbox/1]).

-define(launcher, "scripts/run_gleam_serve.sh").
-define(program, ["gleam", "build", "erlang-shipment"]).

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

%% These start a copy of the launcher, in a tree of its own.

start_unbuilt(Arguments) ->
    Folder = tree(),
    %% `mkdir` may have come before the build.
    ok = filelib:ensure_path(filename:join([Folder | ?program])),
    start(Folder, filename:join(Folder, "cwd"), filename:join(Folder, ?launcher), Arguments, []).

%% With CDPATH, `cd` prints where it went, if the launcher is called by its relative
%% name. `env` keeps that name, and the `exec` of a shell would make it absolute.
start_without_erlang(Arguments) ->
    Folder = built_tree(),
    Tools = filename:join(Folder, "tools"),
    ok = filelib:ensure_path(Tools),
    [symlink(os:find_executable(Tool), filename:join(Tools, Tool)) || Tool <- ["dirname", "env", "ps", "sed", "sh", "tr"]],
    start(Folder, Folder, "env", [?launcher | Arguments], [{<<"PATH">>, list_to_binary(Tools)}, {<<"CDPATH">>, <<".">>}]).

%% The launcher stops where it calls this tool, until `release`. Its temporary folder
%% is the folder that it runs in.
start_held(Arguments, Tool) ->
    Folder = built_tree(),
    Cwd = filename:join(Folder, "cwd"),
    Held = filename:join([Folder, ".pixi/envs/default/bin", binary_to_list(Tool)]),
    ok = filelib:ensure_dir(Held),
    Text = [
        "#!/bin/sh\n: >'", Folder, "/held'\n",
        "while [ ! -e '", Folder, "/released' ]; do sleep 0.02; done\n",
        "exec '", os:find_executable(binary_to_list(Tool)), "' \"$@\"\n"
    ],
    ok = file:write_file(Held, Text),
    ok = file:change_mode(Held, 8#755),
    start(Folder, Cwd, filename:join(Folder, ?launcher), Arguments, [{<<"TMPDIR">>, list_to_binary(Cwd)}]).

is_held({program, _, _, Folder}) -> filelib:is_file(filename:join(Folder, "held")).

release({program, _, _, Folder}) ->
    ok = file:write_file(filename:join(Folder, "released"), <<>>),
    nil.

tree() ->
    Folder = folder(),
    Copy = filename:join(Folder, ?launcher),
    ok = filelib:ensure_dir(Copy),
    {ok, _} = file:copy(launcher(), Copy),
    ok = file:change_mode(Copy, 8#755),
    Folder.

built_tree() ->
    Folder = tree(),
    Program = filename:join([Folder | ?program]),
    ok = filelib:ensure_dir(Program),
    symlink(filename:absname("build/erlang-shipment"), Program),
    Folder.

symlink(Target, Name) -> ok = file:make_symlink(Target, Name).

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
    %% To open the pipe is to wait for the other end.
    Owner = self(),
    Reader = spawn_link(fun() ->
        {ok, File} = file:open(Pipe, [read, raw]),
        Owner ! {self(), is_open},
        receive
            close -> ok = file:close(File)
        end,
        Owner ! {self(), is_closed}
    end),
    receive
        {Reader, is_open} -> ok = file:delete(Pipe)
    after 30000 -> error(no_log)
    end,
    {Program, Reader}.

close_reader(Reader) ->
    Reader ! close,
    receive
        {Reader, is_closed} -> nil
    after 30000 -> error(reader_does_not_close)
    end.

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
    after 30000 -> error(program_does_not_start)
    end.

open(Folder, Cwd, Launcher, Arguments, Environment) ->
    %% The program takes the place of this shell, and so its process id. The watcher
    %% is its child until it ends. After that the id may belong to somebody else.
    Script =
        "out=$1 err=$2; shift 2; exec 5<&0\n"
        %% Such a variable must not disturb the launcher. Erlang cannot pass it on.
        "NOT_TEXT=$(printf '\\377\\376'); export NOT_TEXT\n"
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
    after 30000 -> error(no_keeper)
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
    {ok, Text} = gen_tcp:recv(Socket, Bytes, 30000),
    Text.

%% The process at the other end of this socket, which runs in this VM too.
hold_connection(Socket) ->
    {ok, Ours} = inet:sockname(Socket),
    %% Idle: linked to the socket and to its supervisor, and nothing in the inbox.
    IsIdle = fun(Pid) ->
        case process_info(Pid, [links, message_queue_len]) of
            [{links, [_, _] = Links}, {message_queue_len, 0}] ->
                lists:any(fun(Link) -> is_port(Link) andalso inet:peername(Link) =:= {ok, Ours} end, Links);
            _ ->
                false
        end
    end,
    Find = fun() ->
        [Pid || Name <- maps:keys(ranch:info()), Pid <- ranch:procs(Name, connections), IsIdle(Pid)]
    end,
    Connection = wait_for(Find, 3000),
    true = erlang:suspend_process(Connection),
    Connection.

wait_for_inbox(Connection) ->
    wait_for(
        fun() -> [true || {message_queue_len, N} <- [process_info(Connection, message_queue_len)], N > 0] end, 3000
    ),
    nil.

can_connect(Port) ->
    case gen_tcp:connect({127, 0, 0, 1}, Port, [], 30000) of
        {ok, Socket} -> gen_tcp:close(Socket), true;
        %% The listener closes just now. That does not show that the next one is refused, so
        %% who waits for that has to ask again.
        {error, econnreset} -> true;
        {error, econnrefused} -> false
    end.

supervisors(Port) ->
    Pid = wait_for(fun() -> [Pid || {P, Pid} <- listeners(), P =:= Port] end, 3000),
    {dictionary, Dictionary} = process_info(Pid, dictionary),
    [Child, Root | _] = proplists:get_value('$ancestors', Dictionary),
    [Child, Root].

next_port(Old) -> wait_for(fun() -> [Port || {Port, _} <- listeners(), Port =/= Old] end, 3000).

wait_for(Find, Tries) when Tries > 0 ->
    case Find() of
        [Found] -> Found;
        [] -> timer:sleep(10), wait_for(Find, Tries - 1)
    end.

%% Kills this listener, a child of our supervisor, and returns whether the next one takes
%% no connection: it is suspended, or the service has closed it already. Our supervisor
%% answers only when the start of the next one has returned, and that suspends it.
next_listener_is_shut(Child, Root) ->
    {Id, Child, _, _} = lists:keyfind(Child, 2, supervisor:which_children(Root)),
    exit(Child, kill),
    wait_for(fun() -> is_shut(lists:keyfind(Id, 1, supervisor:which_children(Root)), Child) end, 3000).

is_shut({_, undefined, _, _}, _Old) -> [true];
is_shut({_, Old, _, _}, Old) -> [];
is_shut({_, Next, _, _}, _Old) ->
    try
        [Name] = [Name || {{ranch_listener_sup, Name}, _, _, _} <- supervisor:which_children(Next)],
        [ranch:get_status(Name) =:= suspended]
    catch
        %% It ends just now.
        _:_ -> []
    end.

%% Only the tests of one module run at a time, and each stops its service. ranch
%% fails to answer while a listener comes or goes.
listeners() ->
    try
        [{Port, Pid} || #{port := Port, pid := Pid, status := running} <- maps:values(ranch:info())]
    catch
        _:_ -> []
    end.

capture_warnings(Run) ->
    Self = self(),
    ok = logger:add_handler(?MODULE, pachinko_owner_test_ffi, #{config => Self, level => warning}),
    try
        Run()
    after
        logger:remove_handler(?MODULE)
    end,
    [Entry || {_, Text} = Entry <- captured(), string:prefix(Text, "report") =:= nomatch].

captured() ->
    receive
        {pachinko_owner_test_ffi, Entry} -> [Entry | captured()]
    after 0 -> []
    end.
