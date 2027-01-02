"""Shared pytest fixtures for rvce-cli tests."""

import pytest


@pytest.fixture(autouse=True)
def isolate_config(tmp_path, monkeypatch):
    """Prevent tests from reading a developer's real config.toml."""
    monkeypatch.setenv("RVCE_CLI_CONFIG", str(tmp_path / "nonexistent-config.toml"))
