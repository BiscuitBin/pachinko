%% Runs the Gleam tests with every production module instrumented by OTP's
%% `cover`. scripts/gleam_coverage.py compiles it into gleam/build/coverage/ and
%% starts it, so it is never a part of the service.
-module(gleam_coverage_ffi).
-export([main/1]).

%% The input is JSON: the compiled production modules, the names of the test
%% modules, and the file for the result. The result maps each production module
%% to its [line, calls] pairs.
main([InputFile]) ->
    {ok, Input} = file:read_file(InputFile),
    #{<<"beams">> := Beams, <<"tests">> := Tests, <<"output">> := Output} = json:decode(Input),
    {ok, _} = cover:start(),
    %% Before the application starts, so that its start is counted too.
    Modules = [instrument(Beam) || Beam <- Beams],
    {ok, _} = application:ensure_all_started(pachinko),
    %% gleeunit's own timeouts; its main/0 would stop the VM before the report.
    Result = eunit:test([binary_to_atom(Test) || Test <- Tests], [{scale_timeouts, 10}]),
    Lines = maps:from_list([{Module, lines(Module)} || Module <- Modules]),
    ok = file:write_file(Output, json:encode(Lines)),
    halt(case Result of ok -> 0; _ -> 1 end).

instrument(Beam) ->
    {ok, Module} = cover:compile_beam(binary_to_list(Beam)),
    Module.

lines(Module) ->
    {ok, Rows} = cover:analyse(Module, calls, line),
    [[Line, Calls] || {{_, Line}, Calls} <- Rows].
