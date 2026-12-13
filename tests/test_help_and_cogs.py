"""Help formatting with stand-ins, plus a real cog-load smoke test."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import pytest

from bot.help_cmd import build_help_sections, command_line, group_commands


@dataclass
class FakeCommand:
    name: str
    cog_name: str | None = None
    hidden: bool = False
    signature: str = ""
    short_doc: str = ""


def test_grouping_skips_hidden_and_sorts() -> None:
    commands = [
        FakeCommand("uptime", "Utility"),
        FakeCommand("ping", "Utility"),
        FakeCommand("secret", "Utility", hidden=True),
        FakeCommand("kick", "Moderation"),
        FakeCommand("loose"),
    ]
    groups = group_commands(commands)  # type: ignore[arg-type]
    assert [c.name for c in groups["Utility"]] == ["ping", "uptime"]
    assert [c.name for c in groups["General"]] == ["loose"]
    assert "secret" not in str(groups)


def test_command_line_format() -> None:
    cmd = FakeCommand("kick", "Moderation", signature="<member> [reason]",
                      short_doc="Kick a member")
    assert command_line(cmd, "!") == "`!kick <member> [reason]` — Kick a member"
    bare = FakeCommand("ping", "Utility")
    assert command_line(bare, "!") == "`!ping`"


def test_help_sections_shape() -> None:
    sections = build_help_sections(
        [FakeCommand("ping", "Utility", short_doc="Latency")], "!"  # type: ignore[arg-type]
    )
    assert sections == [("Utility", ["`!ping` — Latency"])]


def test_cogs_load_and_register_commands() -> None:
    """Real intake test: build the bot offline, load cogs, inspect commands."""
    discord = pytest.importorskip("discord")
    del discord
    from bot.bot import SeedBot, discover_cogs
    from bot.config import BotConfig

    assert discover_cogs() == ["bot.cogs.moderation", "bot.cogs.utility"]

    async def load() -> set[str]:
        bot = SeedBot(BotConfig(token="offline-test-token", log_file=None))
        try:
            await bot.setup_hook()
            return {cmd.name for cmd in bot.commands}
        finally:
            await bot.close()

    names = asyncio.run(load())
    expected = {
        "ping", "uptime", "userinfo", "serverinfo", "avatar", "invite",
        "kick", "ban", "unban", "timeout", "untimeout", "clear", "slowmode",
        "help",
    }
    assert expected <= names


def test_ping_survives_nan_latency() -> None:
    """discord.py reports NaN latency before the first heartbeat.

    A !ping in the first seconds after startup used to crash on
    round(NaN); it must answer with the still-measuring message.
    """
    pytest.importorskip("discord")
    from bot.bot import SeedBot
    from bot.config import BotConfig

    class FakeCtx:
        def __init__(self) -> None:
            self.sent: list[str] = []

        async def send(self, content: str) -> None:
            self.sent.append(content)

    async def run_ping() -> str:
        bot = SeedBot(BotConfig(token="offline-test-token", log_file=None))
        try:
            await bot.setup_hook()
            utility = bot.get_cog("Utility")
            assert utility is not None
            ctx = FakeCtx()
            await utility.ping.callback(utility, ctx)  # type: ignore[arg-type]
            return ctx.sent[-1]
        finally:
            await bot.close()

    reply = asyncio.run(run_ping())
    assert reply.startswith("Pong")
