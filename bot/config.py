"""Configuration for pybotseed.

Everything the bot needs comes from the environment (or a local ``.env``
file next to ``run.py``). Loading never half-succeeds: either the whole
config is valid, or :class:`ConfigError` lists every problem found so the
person starting the bot can fix them all in one pass instead of playing
whack-a-mole with one error at a time.

This module deliberately knows nothing about discord.py, so the config
layer can be unit-tested without a token, a network, or the library.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

VALID_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off", ""}
MAX_PREFIX_LENGTH = 5
DEFAULT_PREFIX = "!"
DEFAULT_STATUS = "pybotseed | !help"


class ConfigError(Exception):
    """Raised when configuration is missing or invalid.

    Carries every problem found, not just the first one.
    """

    def __init__(self, problems: list[str]) -> None:
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


@dataclass(frozen=True)
class BotConfig:
    """Validated bot settings. Construct via :func:`load_config`."""

    token: str = field(repr=False)
    prefix: str = DEFAULT_PREFIX
    owner_ids: frozenset[int] = frozenset()
    log_level: str = "INFO"
    log_file: Path | None = Path("logs/pybotseed.log")
    status_text: str = DEFAULT_STATUS
    mod_log_channel_id: int | None = None
    sync_commands: bool = False
    # None means "load every cog in bot/cogs"; a tuple pins the list.
    cogs: tuple[str, ...] | None = None

    def summary(self) -> str:
        """One-line, token-free description safe to log at startup."""
        owners = ",".join(str(i) for i in sorted(self.owner_ids)) or "none"
        modlog = self.mod_log_channel_id or "off"
        return (
            f"prefix={self.prefix!r} owners={owners} "
            f"log_level={self.log_level} mod_log={modlog} "
            f"sync_commands={self.sync_commands}"
        )


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse a simple ``KEY=value`` .env file.

    Blank lines and ``#`` comments are skipped, surrounding quotes on the
    value are stripped, and a leading ``export `` is tolerated. Lines
    without ``=`` are ignored rather than fatal — a stray comment in a
    hand-edited file should not stop the bot from starting.
    """
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def _parse_bool(raw: str, name: str, problems: list[str]) -> bool:
    lowered = raw.strip().lower()
    if lowered in TRUE_VALUES:
        return True
    if lowered in FALSE_VALUES:
        return False
    problems.append(f"{name} must be a boolean (true/false), got {raw!r}")
    return False


def _parse_id_list(raw: str, name: str, problems: list[str]) -> frozenset[int]:
    ids: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            ids.add(int(part))
        except ValueError:
            problems.append(f"{name} contains a non-numeric id: {part!r}")
    return frozenset(ids)


def _parse_optional_id(
    raw: str, name: str, problems: list[str]
) -> int | None:
    raw = raw.strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        problems.append(f"{name} must be a numeric channel id, got {raw!r}")
        return None


def load_config(
    env: Mapping[str, str] | None = None,
    env_file: Path | None = Path(".env"),
) -> BotConfig:
    """Build a :class:`BotConfig` from ``env`` (defaults to os.environ).

    Values from the real environment win over values in ``env_file``.
    Raises :class:`ConfigError` listing every problem found.
    """
    merged: dict[str, str] = {}
    if env_file is not None:
        merged.update(parse_env_file(env_file))
    merged.update(dict(os.environ if env is None else env))

    problems: list[str] = []

    token = merged.get("DISCORD_TOKEN", "").strip()
    if not token:
        problems.append(
            "DISCORD_TOKEN is missing — copy .env.example to .env and "
            "paste your bot token from the Discord developer portal"
        )

    prefix = merged.get("PREFIX", DEFAULT_PREFIX).strip() or DEFAULT_PREFIX
    if len(prefix) > MAX_PREFIX_LENGTH or any(ch.isspace() for ch in prefix):
        problems.append(
            f"PREFIX must be 1-{MAX_PREFIX_LENGTH} characters with no "
            f"spaces, got {prefix!r}"
        )

    owner_ids = _parse_id_list(
        merged.get("OWNER_IDS", ""), "OWNER_IDS", problems
    )

    log_level = merged.get("LOG_LEVEL", "INFO").strip().upper() or "INFO"
    if log_level not in VALID_LOG_LEVELS:
        problems.append(
            f"LOG_LEVEL must be one of {', '.join(VALID_LOG_LEVELS)}, "
            f"got {log_level!r}"
        )

    log_file_raw = merged.get("LOG_FILE", "logs/pybotseed.log").strip()
    log_file = Path(log_file_raw) if log_file_raw else None

    status_text = merged.get("STATUS_TEXT", DEFAULT_STATUS).strip()
    if len(status_text) > 128:
        problems.append("STATUS_TEXT is longer than Discord's 128-char limit")
        status_text = status_text[:128]

    mod_log_channel_id = _parse_optional_id(
        merged.get("MOD_LOG_CHANNEL_ID", ""), "MOD_LOG_CHANNEL_ID", problems
    )

    sync_commands = _parse_bool(
        merged.get("SYNC_COMMANDS", "false"), "SYNC_COMMANDS", problems
    )

    cogs_raw = merged.get("COGS", "").strip()
    cogs: tuple[str, ...] | None = None
    if cogs_raw:
        cogs = tuple(part.strip() for part in cogs_raw.split(",") if part.strip())

    if problems:
        raise ConfigError(problems)

    return BotConfig(
        token=token,
        prefix=prefix,
        owner_ids=owner_ids,
        log_level=log_level,
        log_file=log_file,
        status_text=status_text or DEFAULT_STATUS,
        mod_log_channel_id=mod_log_channel_id,
        sync_commands=sync_commands,
        cogs=cogs,
    )
