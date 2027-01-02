-module(pachinko_owner_test_ffi).
%% Gleam prints a warning of the Erlang compiler, and would go on.
-compile(warnings_as_errors).
-export([capture_logs/1, log/2, children/1, receivers_of/2]).

%% Runs the function, and returns the errors that were logged in the meantime. Each
%% report of OTP is there too, as a text that begins with `report`.
capture_logs(Run) ->
    Self = self(),
    ok = logger:add_handler(?MODULE, ?MODULE, #{config => Self, level => error}),
    try
        Run()
    after
        logger:remove_handler(?MODULE)
    end,
    collect().

log(#{level := Level, msg := {Format, Arguments}}, #{config := Pid}) when is_list(Arguments) ->
    Pid ! {?MODULE, {atom_to_binary(Level), unicode:characters_to_binary(io_lib:format(Format, Arguments))}};
log(#{level := Level, msg := Report}, #{config := Pid}) ->
    Text = io_lib:format("report ~0p", [Report]),
    Pid ! {?MODULE, {atom_to_binary(Level), unicode:characters_to_binary(Text)}}.

collect() ->
    receive
        {?MODULE, Entry} -> [Entry | collect()]
    after 0 -> []
    end.

%% The processes that a supervisor runs, in the order that they started in.
children(Supervisor) ->
    Children = supervisor:which_children(Supervisor),
    [Pid || {_Id, Pid, _Type, _Modules} <- lists:keysort(1, Children), is_pid(Pid)].

receivers_of(Sender, Run) ->
    1 = erlang:trace(Sender, true, [send]),
    Run(),
    Delivered = erlang:trace_delivered(Sender),
    receive {trace_delivered, Sender, Delivered} -> ok end,
    1 = erlang:trace(Sender, false, [send]),
    traced(Sender).

traced(Sender) ->
    receive
        {trace, Sender, send, _Message, Receiver} -> [Receiver | traced(Sender)]
    after 0 -> []
    end.
