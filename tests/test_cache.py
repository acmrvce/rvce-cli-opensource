from __future__ import annotations

import json
import os
import types
from pathlib import Path

import pytest

import rvce_cli.core.cache as cache_module
from rvce_cli.core.cache import (
    _cache_path,
    clear_cache,
    get_cache_dir,
    get_cached,
    set_cached,
)


def test_get_cache_dir_explicit_overrides_env(tmp_path, monkeypatch):
    monkeypatch.setenv("RVCE_CLI_CACHE_DIR", str(tmp_path / "env-cache"))
    explicit = tmp_path / "explicit-cache"
    assert get_cache_dir(explicit) == explicit


def test_get_cache_dir_env_override(tmp_path, monkeypatch):
    env_cache = tmp_path / "env-cache"
    monkeypatch.setenv("RVCE_CLI_CACHE_DIR", str(env_cache))
    assert get_cache_dir() == env_cache


def test_get_cache_dir_posix(tmp_path, monkeypatch):
    monkeypatch.setattr(
        cache_module,
        "os",
        types.SimpleNamespace(name="posix", environ=os.environ),
    )
    monkeypatch.delenv("RVCE_CLI_CACHE_DIR", raising=False)

    xdg = tmp_path / "xdg"
    monkeypatch.setenv("XDG_CACHE_HOME", str(xdg))
    assert get_cache_dir() == xdg / "rvce-cli"

    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    assert get_cache_dir() == tmp_path / "home" / ".cache" / "rvce-cli"


def test_get_cache_dir_windows(tmp_path, monkeypatch):
    monkeypatch.setattr(
        cache_module,
        "os",
        types.SimpleNamespace(name="nt", environ=os.environ),
    )
    monkeypatch.delenv("RVCE_CLI_CACHE_DIR", raising=False)

    local_app_data = tmp_path / "LocalAppData"
    monkeypatch.setenv("LOCALAPPDATA", str(local_app_data))
    assert get_cache_dir() == local_app_data / "rvce-cli" / "Cache"

    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    assert (
        get_cache_dir()
        == tmp_path / "home" / "AppData" / "Local" / "rvce-cli" / "Cache"
    )


@pytest.mark.parametrize(
    "key",
    [
        "../secret",
        "a/b",
        "a\\b",
        "CON",
        "NUL",
        "user:name?*<>|",
        "x" * 200,
    ],
)
def test_key_safety_keeps_files_inside_cache_dir(tmp_path, key):
    path = _cache_path(tmp_path, key)
    assert path.parent == tmp_path
    assert set_cached(key, {"ok": True}, cache_dir=tmp_path, now=lambda: 100.0) is True
    assert list(tmp_path.iterdir()) == [path]
    assert get_cached(key, 60, cache_dir=tmp_path, now=lambda: 110.0) == {"ok": True}


def test_key_case_sensitivity(tmp_path):
    assert set_cached(
        "Tourist", {"case": "upper"}, cache_dir=tmp_path, now=lambda: 100.0
    )
    assert set_cached(
        "tourist", {"case": "lower"}, cache_dir=tmp_path, now=lambda: 100.0
    )
    assert get_cached("Tourist", 60, cache_dir=tmp_path, now=lambda: 110.0) == {
        "case": "upper"
    }
    assert get_cached("tourist", 60, cache_dir=tmp_path, now=lambda: 110.0) == {
        "case": "lower"
    }


@pytest.mark.parametrize("bad_key", ["", "   ", "\t\n"])
def test_empty_or_whitespace_keys_raise_value_error(tmp_path, bad_key):
    with pytest.raises(ValueError):
        get_cached(bad_key, 60, cache_dir=tmp_path)
    with pytest.raises(ValueError):
        get_cached(bad_key, 0, cache_dir=tmp_path)
    with pytest.raises(ValueError):
        set_cached(bad_key, {"a": 1}, cache_dir=tmp_path)
    with pytest.raises(ValueError):
        clear_cache(bad_key, cache_dir=tmp_path)


def test_round_trip_and_falsy_values(tmp_path):
    assert get_cached("missing", 60, cache_dir=tmp_path, now=lambda: 100.0) is None

    for idx, value in enumerate([[], {}, 0, False, {"items": [1, 2]}]):
        key = f"key-{idx}"
        assert set_cached(key, value, cache_dir=tmp_path, now=lambda: 100.0) is True
        cached = get_cached(key, 60, cache_dir=tmp_path, now=lambda: 110.0)
        assert cached == value
        assert type(cached) is type(value)


def test_ttl_boundaries_and_clock(tmp_path):
    assert set_cached("cf", [1, 2], cache_dir=tmp_path, now=lambda: 100.0) is True

    assert get_cached("cf", 60.0, cache_dir=tmp_path, now=lambda: 159.9) == [1, 2]
    assert get_cached("cf", 60.0, cache_dir=tmp_path, now=lambda: 160.0) is None
    assert get_cached("cf", 5.0, cache_dir=tmp_path, now=lambda: 105.0) is None
    assert get_cached("cf", 0.0, cache_dir=tmp_path, now=lambda: 100.0) is None
    assert get_cached("cf", -1.0, cache_dir=tmp_path, now=lambda: 100.0) is None
    assert get_cached("cf", 60.0, cache_dir=tmp_path, now=lambda: 99.0) is None


@pytest.mark.parametrize(
    "raw_text",
    [
        "{not json",
        "[1, 2, 3]",
        json.dumps({"data": []}),
        json.dumps({"fetched_at": 100.0}),
        json.dumps({"fetched_at": "100.0", "data": []}),
        json.dumps({"fetched_at": True, "data": []}),
        json.dumps({"fetched_at": False, "data": []}),
        '{"fetched_at": NaN, "data": []}',
        '{"fetched_at": Infinity, "data": []}',
    ],
)
def test_corrupt_or_invalid_envelope_returns_none(tmp_path, raw_text):
    path = _cache_path(tmp_path, "broken")
    path.write_text(raw_text, encoding="utf-8")
    assert get_cached("broken", 60.0, cache_dir=tmp_path, now=lambda: 110.0) is None


def test_non_json_serializable_raises_before_creating_dir(tmp_path):
    cache_dir = tmp_path / "nonexistent"
    with pytest.raises(TypeError):
        set_cached("bad", object(), cache_dir=cache_dir)
    assert not cache_dir.exists()


def test_clear_cache_single_all_and_missing(tmp_path):
    missing_dir = tmp_path / "missing"
    clear_cache(cache_dir=missing_dir)
    clear_cache("nope", cache_dir=missing_dir)

    assert set_cached("k1", 1, cache_dir=tmp_path, now=lambda: 100.0) is True
    assert set_cached("k2", 2, cache_dir=tmp_path, now=lambda: 100.0) is True
    unrelated = tmp_path / "notes.txt"
    unrelated.write_text("keep", encoding="utf-8")
    subdir = tmp_path / "subdir"
    subdir.mkdir()

    clear_cache("k1", cache_dir=tmp_path)
    assert get_cached("k1", 60.0, cache_dir=tmp_path, now=lambda: 110.0) is None
    assert get_cached("k2", 60.0, cache_dir=tmp_path, now=lambda: 110.0) == 2

    clear_cache(cache_dir=tmp_path)
    assert get_cached("k2", 60.0, cache_dir=tmp_path, now=lambda: 110.0) is None
    assert unrelated.exists()
    assert subdir.is_dir()


def test_set_cached_unwritable_dir_returns_false(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    cache_dir = blocker / "sub"
    assert set_cached("k", {"v": 1}, cache_dir=cache_dir) is False


def test_set_cached_os_replace_failure_cleans_up_temp_files(tmp_path, monkeypatch):
    def fail_replace(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", fail_replace)
    assert set_cached("k", {"v": 1}, cache_dir=tmp_path, now=lambda: 100.0) is False
    assert list(tmp_path.iterdir()) == []
