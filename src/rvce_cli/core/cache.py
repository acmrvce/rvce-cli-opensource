"""Lightweight JSON file cache for API-backed commands."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any


def get_cache_dir(cache_dir: Path | None = None) -> Path:
    """Resolve the cache directory for rvce-cli."""
    if cache_dir is not None:
        return cache_dir

    env_dir = os.environ.get("RVCE_CLI_CACHE_DIR", "").strip()
    if env_dir:
        return Path(env_dir)

    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            return Path(local_app_data) / "rvce-cli" / "Cache"
        return Path.home() / "AppData" / "Local" / "rvce-cli" / "Cache"

    xdg_cache_home = os.environ.get("XDG_CACHE_HOME", "").strip()
    if xdg_cache_home:
        return Path(xdg_cache_home) / "rvce-cli"
    return Path.home() / ".cache" / "rvce-cli"


def _cache_path(root: Path, key: str) -> Path:
    if not isinstance(key, str) or not key.strip():
        raise ValueError("Cache key must be a non-empty string")

    prefix = re.sub(r"[^a-zA-Z0-9_-]+", "_", key).strip("_")[:32]
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    filename = f"{prefix}_{digest}.json" if prefix else f"{digest}.json"
    return root / filename


def get_cached(
    key: str,
    ttl: float,
    *,
    cache_dir: Path | None = None,
    now: Callable[[], float] = time.time,
) -> Any:
    """Return cached data for key if present and fresher than ttl, else None."""
    target = _cache_path(get_cache_dir(cache_dir), key)
    if ttl <= 0:
        return None

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None

    if (
        not isinstance(payload, dict)
        or "fetched_at" not in payload
        or "data" not in payload
    ):
        return None

    fetched_at = payload["fetched_at"]
    if (
        isinstance(fetched_at, bool)
        or not isinstance(fetched_at, (int, float))
        or not math.isfinite(fetched_at)
    ):
        return None

    age = now() - fetched_at
    if not (0 <= age < ttl):
        return None

    return payload["data"]


def set_cached(
    key: str,
    data: Any,
    *,
    cache_dir: Path | None = None,
    now: Callable[[], float] = time.time,
) -> bool:
    """Atomically write data to the cache; return False on I/O error."""
    root = get_cache_dir(cache_dir)
    target = _cache_path(root, key)
    encoded = json.dumps({"fetched_at": float(now()), "data": data})

    tmp_path: Path | None = None
    try:
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=root,
            prefix=f".{target.stem}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(encoded)
        os.replace(tmp_path, target)
        tmp_path = None
        return True
    except OSError:
        return False
    finally:
        if tmp_path is not None:
            try:
                tmp_path.unlink()
            except OSError:
                pass


def clear_cache(key: str | None = None, *, cache_dir: Path | None = None) -> None:
    """Remove a single cached key or all .json cache files in the cache directory."""
    root = get_cache_dir(cache_dir)
    if key is not None:
        target = _cache_path(root, key)
        try:
            target.unlink()
        except OSError:
            pass
        return

    if root.is_dir():
        for entry in root.glob("*.json"):
            if entry.is_file():
                try:
                    entry.unlink()
                except OSError:
                    pass
