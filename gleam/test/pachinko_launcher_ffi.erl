%% Obeys the words that gleam/blackbox/launcher.py lists. For tests only.
-module(pachinko_launcher_ffi).
-compile(warnings_as_errors).
-export([obey_standard_input/1]).

%% `Main` is the process that runs the service, and is linked to its supervisor.
%% One process does it all, because a process stays suspended only as long as the
%% one that suspended it lives.
obey_standard_input(Main) ->
    spawn(fun() ->
        Input = open_port({fd, 0, 0}, [in, eof, binary, {line, 100}]),
        obey(Input, Main, none)
    end),
    nil.

%% `Held` is the board supervisor while `hold` keeps it from starting a new board,
%% with the board that it had. It answers no question then.
obey(Input, Main, Held) ->
    receive
        {Input, {data, {eol, Word}}} ->
            Next = act(Word, Main, Held),
            io:put_chars(["done ", Word, "\n"]),
            obey(Input, Main, Next);
        %% The test has gone, so the service must not stay.
        {Input, eof} -> erlang:halt(1)
    end.

act(<<"suspend">>, Main, none) ->
    {_, Board} = find_board(Main),
    true = erlang:suspend_process(Board),
    none;
act(<<"resume">>, Main, none) ->
    {_, Board} = find_board(Main),
    true = erlang:resume_process(Board),
    none;
act(<<"hold">>, Main, none) ->
    {Supervisor, Board} = find_board(Main),
    true = erlang:suspend_process(Supervisor),
    {Supervisor, Board};
act(<<"go">>, _Main, {Supervisor, _Board}) ->
    true = erlang:resume_process(Supervisor),
    none;
act(<<"crash">>, _Main, {_, Board} = Held) ->
    kill(Board),
    Held;
act(<<"crash">>, Main, none) ->
    {_, Board} = find_board(Main),
    kill(Board),
    none.

kill(Board) ->
    Monitor = monitor(process, Board),
    exit(Board, kill),
    receive
        {'DOWN', Monitor, process, Board, killed} -> ok
    end.

%% The board is the first child of the board supervisor, which is the last child of
%% the top-level supervisor (gleam/src/pachinko/board_owner.gleam).
find_board(Main) ->
    {links, Links} = process_info(Main, links),
    [Top] = [Pid || Pid <- Links, is_pid(Pid), is_supervisor(Pid)],
    {_, Supervisor, supervisor, _} = lists:last(lists:keysort(1, supervisor:which_children(Top))),
    {_, Board, worker, _} = hd(lists:keysort(1, supervisor:which_children(Supervisor))),
    {Supervisor, Board}.

is_supervisor(Pid) ->
    {dictionary, Dictionary} = process_info(Pid, dictionary),
    case lists:keyfind('$initial_call', 1, Dictionary) of
        {_, {supervisor, _, _}} -> true;
        _ -> false
    end.
