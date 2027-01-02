-module(pachinko_json_ffi).
-export([decode/2]).

%% Reads a body through OTP's json module into the types of
%% pachinko/json_reader.gleam. The module itself accepts four things that the
%% service refuses: a duplicate field, which the last one would win; any depth;
%% `-0`, which reaches a callback as `0`; and bytes after the value.
decode(Body, MaxDepth) ->
    try json:decode(Body, {0, root}, callbacks(MaxDepth)) of
        {Value, _Root, <<>>} ->
            case has_negative_zero(Body) of
                true -> {error, negative_zero};
                false -> {ok, value(Value)}
            end;
        {_Value, _Root, _Rest} ->
            {error, trailing_data}
    catch
        throw:{json_fault, Fault} -> {error, Fault};
        error:unexpected_end -> {error, not_json};
        error:{invalid_byte, _Byte} -> {error, not_json};
        error:{unexpected_sequence, _Bytes} -> {error, not_json}
    end.

%% Each accumulator is a pair of its depth and what it holds. A container takes
%% its depth from the one around it, so no count is left to take back at its end.
callbacks(MaxDepth) ->
    Start = fun(Empty) ->
        fun
            ({Depth, _Around}) when Depth < MaxDepth -> {Depth + 1, Empty};
            (_Around) -> throw({json_fault, too_deep})
        end
    end,
    #{
        object_start => Start(#{}),
        object_push => fun push_field/3,
        object_finish => fun({_Depth, Fields}, Around) -> {{json_object, Fields}, Around} end,
        array_start => Start([]),
        array_push => fun(Value, {Depth, Values}) -> {Depth, [value(Value) | Values]} end,
        array_finish => fun({_Depth, Values}, Around) ->
            {{json_array, lists:reverse(Values)}, Around}
        end,
        integer => fun integer/1,
        %% No float is ever wanted, and converting a large exponent would fail.
        float => fun(_Text) -> json_other_number end,
        %% A copy, because the string is a part of the body and would keep all of
        %% it in memory.
        string => fun(Text) -> {json_string, binary:copy(Text)} end,
        null => json_null
    }.

push_field({json_string, Name}, _Value, {_Depth, Fields}) when is_map_key(Name, Fields) ->
    throw({json_fault, {duplicate_field, Name}});
push_field({json_string, Name}, Value, {Depth, Fields}) ->
    {Depth, Fields#{Name => value(Value)}}.

%% OTP has no callback for booleans.
value(Boolean) when is_boolean(Boolean) -> {json_boolean, Boolean};
value(Value) -> Value.

%% Converting a few million digits takes long and then fails.
integer(Text) when byte_size(Text) > 20 -> json_other_number;
integer(Text) -> {json_integer, binary_to_integer(Text)}.

%% Looks for the number `-0` in a body that is valid JSON. Most bodies hold no
%% `-0` at all, and need no walk past their strings.
has_negative_zero(Body) ->
    binary:match(Body, <<"-0">>) =/= nomatch andalso outside_string(Body).

outside_string(<<"-0", Rest/binary>>) ->
    case Rest of
        <<Next, _/binary>> when Next =:= $.; Next =:= $e; Next =:= $E -> outside_string(Rest);
        _ -> true
    end;
outside_string(<<$", Rest/binary>>) -> inside_string(Rest);
%% An exponent may be `e-0`, which is no number of its own.
outside_string(<<E, "-", Rest/binary>>) when E =:= $e; E =:= $E -> outside_string(Rest);
outside_string(<<_, Rest/binary>>) -> outside_string(Rest);
outside_string(<<>>) -> false.

inside_string(<<$\\, _, Rest/binary>>) -> inside_string(Rest);
inside_string(<<$", Rest/binary>>) -> outside_string(Rest);
inside_string(<<_, Rest/binary>>) -> inside_string(Rest).
