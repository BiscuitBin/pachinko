"""Smoke tests for the `record_queue` Python bindings."""

import record_queue


def test_version_is_non_empty_string() -> None:
    ver = record_queue.version()
    assert isinstance(ver, str)
    assert ver != ""


def test_public_exports_exist() -> None:
    for name in record_queue.__all__:
        assert hasattr(record_queue, name)
