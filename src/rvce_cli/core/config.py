"""TOML configuration file loader for default command values."""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path
from typing import Any, TypeVar

from rvce_cli.core.formatting import fail

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

T = TypeVar("T")


def get_config_path() -> Path:
    """Resolve the config.toml path for rvce-cli."""
    env_path = os.environ.get("RVCE_CLI_CONFIG", "").strip()
    if env_path:
        return Path(env_path).expanduser()

    if os.name == "nt":
        app_data = os.environ.get("APPDATA", "").strip()
        if app_data:
            return Path(app_data) / "rvce-cli" / "config.toml"
        return Path.home() / "AppData" / "Roaming" / "rvce-cli" / "config.toml"

    xdg_config_home = os.environ.get("XDG_CONFIG_HOME", "").strip()
    if xdg_config_home:
        return Path(xdg_config_home) / "rvce-cli" / "config.toml"
    return Path.home() / ".config" / "rvce-cli" / "config.toml"


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Load and parse the TOML config file; return {} if it does not exist."""
    config_path = path if path is not None else get_config_path()
    try:
        with config_path.open("rb") as handle:
            return tomllib.load(handle)
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        fail(f"Could not read config file '{config_path}': {exc}")


def _format_expected_types(expected_type: type[Any] | tuple[type[Any], ...]) -> str:
    if isinstance(expected_type, tuple):
        return " or ".join(t.__name__ for t in expected_type)
    return expected_type.__name__


def get_config_value(
    section: str,
    key: str,
    expected_type: type[T] | tuple[type[Any], ...],
    default: T,
    *,
    path: Path | None = None,
) -> T:
    """Return a validated [section].key value from config.toml, or default."""
    config_path = path if path is not None else get_config_path()
    data = load_config(config_path)

    if section not in data:
        return default

    table = data[section]
    if not isinstance(table, dict):
        fail(
            f"Invalid config in '{config_path}': "
            f"[{section}] must be a table, got {type(table).__name__}."
        )

    if key not in table:
        return default

    value = table[key]
    expected_tuple = (
        expected_type if isinstance(expected_type, tuple) else (expected_type,)
    )
    expects_int = int in expected_tuple
    expects_float = float in expected_tuple

    if (
        (expects_int or expects_float)
        and bool not in expected_tuple
        and isinstance(value, bool)
    ):
        fail(
            f"Invalid config in '{config_path}': "
            f"[{section}].{key} must be {_format_expected_types(expected_type)}, "
            "got bool."
        )

    if expects_float and isinstance(value, float) and not math.isfinite(value):
        fail(
            f"Invalid config in '{config_path}': "
            f"[{section}].{key} must be a finite number, got {value}."
        )

    if expects_float and not expects_int and isinstance(value, int):
        return float(value)  # type: ignore[return-value]

    if not isinstance(value, expected_tuple):
        fail(
            f"Invalid config in '{config_path}': "
            f"[{section}].{key} must be {_format_expected_types(expected_type)}, "
            f"got {type(value).__name__}."
        )

    return value  # type: ignore[return-value]
