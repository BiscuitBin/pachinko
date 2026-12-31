"""Type stubs for the compiled `record_queue._native` extension module."""

type _ShedRow[T] = tuple[str, int, T, str, object]

def version() -> str:
    """Return the version string of the underlying Rust crate."""
    ...

class _NativeRefusal(Exception):
    """A refused call. Its one argument is the refusal's tag."""

class _NativeQueue[T]:
    """The queue behind `RecordQueue`. Outcomes and shed reasons are string tags."""

    def __init__(self) -> None: ...
    def publish(self, key: str, rank: int, payload: T) -> tuple[str, _ShedRow[T] | None]: ...
    def __len__(self) -> int: ...
    def __contains__(self, key: object) -> bool: ...
