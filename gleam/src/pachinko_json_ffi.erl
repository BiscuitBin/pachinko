-module(pachinko_json_ffi).
-export([read_value/3]).

%% Reads the JSON value that a text starts with through OTP's json module, into
%% the types of pachinko/json_reader.gleam, and gives back what follows it. The
%% module itself accepts a duplicate field, which the last one would win, and it
%% passes `-0` to a callback as `0`. The rest that is refused here bounds the
%% work: reading stops at the first thing that no valid request holds.
read_value(Text, MaxDepth, MaxFields) when is_binary(Text) ->
    try json:decode(Text, {0, root}, callbacks(MaxDepth, MaxFields)) of
        {Value, _Root, Rest} ->
            Read = binary_part(Text, 0, byte_size(Text) - byte_size(Rest)),
            case has_negative_zero(Read) of
                true -> {error, negative_zero};
                false -> {ok, {value(Value), Rest}}
            end
    catch
        throw:{json_fault, Fault} -> {error, Fault};
        error:unexpected_end -> {error, not_json};
        error:{invalid_byte, _Byte} -> {error, not_json};
        error:{unexpected_sequence, _Bytes} -> {error, not_json}
    end;
%% Bits that are no whole number of bytes.
read_value(_Text, _MaxDepth, _MaxFields) ->
    {error, not_json}.

%% The accumulator of an object is a pair of its depth and its fields. An object
%% takes its depth from the one around it, so no count is left to take back at its
%% end.
callbacks(MaxDepth, MaxFields) ->
    #{
        object_start => fun
            ({Depth, _Around}) when Depth < MaxDepth -> {Depth + 1, #{}};
            (_Around) -> throw({json_fault, too_deep})
        end,
        object_push => fun
            ({json_string, Name}, _Value, {_Depth, Fields}) when is_map_key(Name, Fields) ->
                throw({json_fault, {duplicate_field, Name}});
            (_Name, _Value, {_Depth, Fields}) when map_size(Fields) >= MaxFields ->
                throw({json_fault, too_many_fields});
            ({json_string, Name}, Value, {Depth, Fields}) ->
                {Depth, Fields#{Name => value(Value)}}
        end,
        object_finish => fun({_Depth, Fields}, Around) -> {{json_object, Fields}, Around} end,
        array_start => fun(_Around) -> throw({json_fault, array_found}) end,
        integer => fun integer/1,
        %% No float is ever wanted, and converting a large exponent would fail.
        float => fun(_Text) -> json_other_number end,
        %% A copy, because the string is a part of the body and would keep all of
        %% it in memory.
        string => fun(Text) -> {json_string, binary:copy(Text)} end,
        null => json_null
    }.

%% OTP has no callback for booleans.
value(Boolean) when is_boolean(Boolean) -> {json_boolean, Boolean};
value(Value) -> Value.

%% Converting a few million digits takes long and then fails.
integer(Text) when byte_size(Text) > 20 -> json_other_number;
integer(Text) -> {json_integer, binary_to_integer(Text)}.

%% Looks for the number `-0` in valid JSON. Most texts hold no `-0` at all, and
%% need no walk past their strings.
has_negative_zero(Text) ->
    binary:match(Text, <<"-0">>) =/= nomatch andalso outside_string(Text).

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
