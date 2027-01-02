"""Smoke tests for the `libpachinko` Python bindings."""

import importlib.metadata

import libpachinko


def test_version_is_exported() -> None:
    assert libpachinko.version() == importlib.metadata.version("libpachinko")
    assert "version" in libpachinko.__all__
