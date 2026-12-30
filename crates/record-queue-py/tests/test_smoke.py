"""Smoke tests for the `record_queue` Python bindings."""

import importlib.metadata

import record_queue


def test_version_matches_package_metadata() -> None:
    expected = importlib.metadata.version("record-queue")
    assert record_queue.version() == expected


def test_public_exports_exist() -> None:
    for name in record_queue.__all__:
        assert hasattr(record_queue, name)
