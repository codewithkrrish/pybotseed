"""Config loading: valid files pass, broken ones report every problem."""

from __future__ import annotations

from pathlib import Path

import pytest

from bot.config import ConfigError, load_config, parse_env_file

BASE_ENV = {"DISCORD_TOKEN": "test-token-not-real"}


def test_minimal_config_loads() -> None:
    config = load_config(env=BASE_ENV, env_file=None)
    assert config.token == "test-token-not-real"
    assert config.prefix == "!"
    assert config.owner_ids == frozenset()


def test_missing_token_is_reported() -> None:
    with pytest.raises(ConfigError) as excinfo:
        load_config(env={}, env_file=None)
    assert any("DISCORD_TOKEN" in p for p in excinfo.value.problems)


def test_all_problems_reported_at_once() -> None:
    bad = {
        "PREFIX": "way too long prefix",
        "LOG_LEVEL": "LOUD",
        "OWNER_IDS": "123,abc",
        "SYNC_COMMANDS": "maybe",
    }
    with pytest.raises(ConfigError) as excinfo:
        load_config(env=bad, env_file=None)
    problems = " ".join(excinfo.value.problems)
    assert "DISCORD_TOKEN" in problems
    assert "PREFIX" in problems
    assert "LOG_LEVEL" in problems
    assert "OWNER_IDS" in problems
    assert "SYNC_COMMANDS" in problems


def test_owner_ids_and_flags_parse() -> None:
    env = {
        **BASE_ENV,
        "OWNER_IDS": "111, 222",
        "MOD_LOG_CHANNEL_ID": "999",
        "SYNC_COMMANDS": "yes",
        "COGS": "bot.cogs.utility, bot.cogs.moderation",
    }
    config = load_config(env=env, env_file=None)
    assert config.owner_ids == frozenset({111, 222})
    assert config.mod_log_channel_id == 999
    assert config.sync_commands is True
    assert config.cogs == ("bot.cogs.utility", "bot.cogs.moderation")


def test_summary_never_contains_token() -> None:
    config = load_config(env=BASE_ENV, env_file=None)
    assert "test-token-not-real" not in config.summary()
    assert "test-token-not-real" not in repr(config)


def test_env_file_parsing(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "# a comment\n"
        "DISCORD_TOKEN=from-file\n"
        'PREFIX="?"\n'
        "export LOG_LEVEL=debug\n"
        "a line without equals\n"
        "\n",
        encoding="utf-8",
    )
    values = parse_env_file(env_path)
    assert values["DISCORD_TOKEN"] == "from-file"
    assert values["PREFIX"] == "?"
    assert values["LOG_LEVEL"] == "debug"


def test_real_env_wins_over_file(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text("DISCORD_TOKEN=file-token\nPREFIX=.\n", encoding="utf-8")
    config = load_config(env={"PREFIX": "!"}, env_file=env_path)
    assert config.prefix == "!"
    assert config.token == "file-token"


def test_missing_env_file_is_not_an_error(tmp_path: Path) -> None:
    config = load_config(env=BASE_ENV, env_file=tmp_path / "nope.env")
    assert config.token == "test-token-not-real"
