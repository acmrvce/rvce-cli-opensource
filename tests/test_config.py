from __future__ import annotations

import json
import os
import types
from pathlib import Path

import pytest
import typer
from rich.text import Text
from typer.testing import CliRunner

import rvce_cli.core.config as config_module
from rvce_cli.core.config import get_config_path, get_config_value, load_config
from rvce_cli.main import app


def _plain_capsys(captured) -> str:
    return Text.from_ansi(captured.out + captured.err).plain


def _assert_path_in_output(path: Path, plain: str) -> None:
    # Collapse whitespace so assertions stay resilient to 80-column Rich wrapping.
    assert "".join(str(path).split()) in "".join(plain.split())


def test_get_config_path_env_override_and_expanduser(tmp_path, monkeypatch):
    custom = tmp_path / "custom.toml"
    monkeypatch.setenv("RVCE_CLI_CONFIG", str(custom))
    assert get_config_path() == custom

    monkeypatch.setenv("RVCE_CLI_CONFIG", "~/my-rvce.toml")
    assert get_config_path() == Path("~/my-rvce.toml").expanduser()
    assert "~" not in str(get_config_path())


def test_get_config_path_posix(tmp_path, monkeypatch):
    monkeypatch.setattr(
        config_module,
        "os",
        types.SimpleNamespace(name="posix", environ=os.environ),
    )
    monkeypatch.delenv("RVCE_CLI_CONFIG", raising=False)

    xdg = tmp_path / "xdg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    assert get_config_path() == xdg / "rvce-cli" / "config.toml"

    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    assert (
        get_config_path() == tmp_path / "home" / ".config" / "rvce-cli" / "config.toml"
    )


def test_get_config_path_windows(tmp_path, monkeypatch):
    monkeypatch.setattr(
        config_module,
        "os",
        types.SimpleNamespace(name="nt", environ=os.environ),
    )
    monkeypatch.delenv("RVCE_CLI_CONFIG", raising=False)

    app_data = tmp_path / "Roaming"
    monkeypatch.setenv("APPDATA", str(app_data))
    assert get_config_path() == app_data / "rvce-cli" / "config.toml"

    monkeypatch.delenv("APPDATA", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    assert (
        get_config_path()
        == tmp_path / "home" / "AppData" / "Roaming" / "rvce-cli" / "config.toml"
    )


def test_get_config_path_blank_env_falls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(
        config_module,
        "os",
        types.SimpleNamespace(name="posix", environ=os.environ),
    )
    monkeypatch.setenv("RVCE_CLI_CONFIG", "   ")
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    assert (
        get_config_path() == tmp_path / "home" / ".config" / "rvce-cli" / "config.toml"
    )


def test_missing_config_returns_empty_and_default(tmp_path):
    missing = tmp_path / "does-not-exist.toml"
    assert load_config(missing) == {}
    assert get_config_value("attendance", "target", int, 85, path=missing) == 85


def test_valid_toml_with_comments_and_types(tmp_path):
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        "# User defaults\n"
        "[attendance]\n"
        "target = 75 # lower threshold\n"
        "ratio = 75.5\n"
        "enabled = true\n"
        'label = "sem6"\n',
        encoding="utf-8",
    )

    assert get_config_value("attendance", "target", int, 85, path=cfg) == 75
    as_float = get_config_value("attendance", "target", float, 85.0, path=cfg)
    assert as_float == 75.0
    assert type(as_float) is float
    assert get_config_value("attendance", "ratio", float, 85.0, path=cfg) == 75.5
    assert get_config_value("attendance", "target", (int, float), 85, path=cfg) == 75
    assert (
        type(get_config_value("attendance", "target", (int, float), 85, path=cfg))
        is int
    )
    assert get_config_value("attendance", "ratio", (int, float), 85, path=cfg) == 75.5
    assert get_config_value("attendance", "enabled", bool, False, path=cfg) is True
    assert get_config_value("attendance", "label", str, "default", path=cfg) == "sem6"
    assert get_config_value("missing_section", "target", int, 85, path=cfg) == 85
    assert get_config_value("attendance", "missing_key", int, 85, path=cfg) == 85


@pytest.mark.parametrize(
    "content, expected_type, expected_fragment",
    [
        ("[attendance\ntarget = 75", int, "Could not read config file"),
        ("attendance = 75\n", int, "[attendance] must be a table"),
        ('[attendance]\ntarget = "75"\n', int, "must be int, got str"),
        ("[attendance]\ntarget = [75]\n", int, "must be int, got list"),
        ("[attendance]\ntarget = 75.5\n", int, "must be int, got float"),
        ("[attendance]\ntarget = true\n", int, "must be int, got bool"),
        ("[attendance]\ntarget = false\n", int, "must be int, got bool"),
        ("[attendance]\ntarget = true\n", float, "must be float, got bool"),
        ("[attendance]\ntarget = false\n", float, "must be float, got bool"),
        ("[attendance]\ntarget = true\n", (int, float), "got bool"),
        ("[attendance]\ntarget = nan\n", float, "must be a finite number"),
        ("[attendance]\ntarget = inf\n", float, "must be a finite number"),
        ("[attendance]\ntarget = -inf\n", float, "must be a finite number"),
    ],
)
def test_invalid_config_calls_fail(
    tmp_path, capsys, content, expected_type, expected_fragment
):
    cfg = tmp_path / "config.toml"
    cfg.write_text(content, encoding="utf-8")

    with pytest.raises(typer.Exit) as exc_info:
        get_config_value("attendance", "target", expected_type, 85, path=cfg)

    assert exc_info.value.exit_code == 1
    plain = _plain_capsys(capsys.readouterr())
    _assert_path_in_output(cfg, plain)
    assert expected_fragment in " ".join(plain.split())


def test_invalid_utf8_config_calls_fail(tmp_path, capsys):
    cfg = tmp_path / "utf16.toml"
    cfg.write_bytes(b"\xff\xfe[attendance]\n")

    with pytest.raises(typer.Exit) as exc_info:
        load_config(cfg)

    assert exc_info.value.exit_code == 1
    plain = _plain_capsys(capsys.readouterr())
    _assert_path_in_output(cfg, plain)
    assert "Could not read config file" in " ".join(plain.split())


def test_config_path_is_directory_fails(tmp_path, capsys):
    cfg_dir = tmp_path / "config-dir"
    cfg_dir.mkdir()

    with pytest.raises(typer.Exit) as exc_info:
        load_config(cfg_dir)

    assert exc_info.value.exit_code == 1
    plain = _plain_capsys(capsys.readouterr())
    _assert_path_in_output(cfg_dir, plain)
    assert "Could not read config file" in " ".join(plain.split())


def test_attendance_cli_precedence(tmp_path, monkeypatch):
    runner = CliRunner()

    # 1. Missing config -> built-in default (85).
    default_res = runner.invoke(
        app, ["attendance", "--attended", "30", "--total", "40", "--json"]
    )
    assert default_res.exit_code == 0
    assert json.loads(default_res.output)["target"] == 85
    assert json.loads(default_res.output)["classes_needed"] == 27

    # 2. Valid config -> config overrides built-in default.
    cfg = tmp_path / "config.toml"
    cfg.write_text("[attendance]\ntarget = 75\n", encoding="utf-8")
    monkeypatch.setenv("RVCE_CLI_CONFIG", str(cfg))

    cfg_res = runner.invoke(
        app, ["attendance", "--attended", "30", "--total", "40", "--json"]
    )
    assert cfg_res.exit_code == 0
    assert json.loads(cfg_res.output)["target"] == 75
    assert json.loads(cfg_res.output)["classes_needed"] == 0

    human_res = runner.invoke(app, ["attendance", "--attended", "30", "--total", "40"])
    assert human_res.exit_code == 0
    assert "75%" in Text.from_ansi(human_res.output).plain

    # 3. Explicit CLI flag -> overrides config.
    cli_res = runner.invoke(
        app,
        ["attendance", "--attended", "30", "--total", "40", "--target", "90", "--json"],
    )
    assert cli_res.exit_code == 0
    assert json.loads(cli_res.output)["target"] == 90
    assert json.loads(cli_res.output)["classes_needed"] == 60


def test_attendance_cli_invalid_config_exits_with_path(tmp_path, monkeypatch):
    cfg = tmp_path / "broken.toml"
    cfg.write_text("[attendance]\ntarget = true\n", encoding="utf-8")
    monkeypatch.setenv("RVCE_CLI_CONFIG", str(cfg))

    res = CliRunner().invoke(app, ["attendance", "--attended", "30", "--total", "40"])
    assert res.exit_code == 1
    plain = Text.from_ansi(res.output).plain
    _assert_path_in_output(cfg, plain)
    assert "must be int, got bool" in " ".join(plain.split())

    # Explicit --target skips config lookup, so user can override even a broken config.
    override_res = CliRunner().invoke(
        app,
        ["attendance", "--attended", "30", "--total", "40", "--target", "80", "--json"],
    )
    assert override_res.exit_code == 0
    assert json.loads(override_res.output)["target"] == 80


def test_attendance_help_documents_default_and_range():
    result = CliRunner().invoke(app, ["attendance", "--help"])
    assert result.exit_code == 0
    cleaned = " ".join(Text.from_ansi(result.output).plain.replace("│", " ").split())
    assert "Range: 1-100 (inclusive). Default: 85." in cleaned
