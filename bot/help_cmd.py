"""A custom help command that reads like a menu, not a dump.

The grouping/formatting logic is kept in plain functions so it can be
tested with stand-in command objects; the ``HelpCommand`` subclass is a
thin shell that renders the result as embeds.
"""

from __future__ import annotations

from typing import Any

EMBED_COLOR = 0x2B2D31
UNCATEGORISED = "General"


def group_commands(commands_list: list[Any]) -> dict[str, list[Any]]:
    """Group visible commands by cog name, sorted within each group."""
    groups: dict[str, list[Any]] = {}
    for command in commands_list:
        if getattr(command, "hidden", False):
            continue
        cog_name = getattr(command, "cog_name", None) or UNCATEGORISED
        groups.setdefault(cog_name, []).append(command)
    for grouped in groups.values():
        grouped.sort(key=lambda cmd: cmd.name)
    return dict(sorted(groups.items()))


def command_line(command: Any, prefix: str) -> str:
    """One help line: ``!kick <member> [reason] — Kick a member``."""
    signature = (getattr(command, "signature", "") or "").strip()
    head = f"{prefix}{command.name}"
    if signature:
        head = f"{head} {signature}"
    brief = (getattr(command, "short_doc", "") or "").strip()
    return f"`{head}` — {brief}" if brief else f"`{head}`"


def build_help_sections(commands_list: list[Any], prefix: str) -> list[tuple[str, list[str]]]:
    """Return ``[(cog_name, [lines...]), ...]`` ready to render."""
    return [
        (cog_name, [command_line(cmd, prefix) for cmd in grouped])
        for cog_name, grouped in group_commands(commands_list).items()
    ]


def make_help_command(prefix: str) -> Any:
    """Build the discord.py HelpCommand subclass instance.

    Imported lazily so the pure helpers above stay usable (and testable)
    in an environment without discord.py installed.
    """
    import discord
    from discord.ext import commands

    class SeedHelpCommand(commands.HelpCommand):
        """Embed-based help, grouped by cog."""

        async def send_bot_help(self, mapping: Any) -> None:
            bot = self.context.bot
            all_commands = [
                cmd for cmds in mapping.values() for cmd in cmds
            ]
            sections = build_help_sections(all_commands, prefix)
            embed = discord.Embed(
                title=f"{bot.user.name if bot.user else 'Bot'} commands",
                description=(
                    f"Prefix: `{prefix}` — slash versions work too where "
                    f"shown. Type `{prefix}help <command>` for details."
                ),
                color=EMBED_COLOR,
            )
            for cog_name, lines in sections:
                embed.add_field(
                    name=cog_name, value="\n".join(lines), inline=False
                )
            if not sections:
                embed.description = "No commands are loaded yet."
            await self.get_destination().send(embed=embed)

        async def send_command_help(self, command: Any) -> None:
            embed = discord.Embed(
                title=command_line(command, prefix),
                description=command.help or command.short_doc or "No description yet.",
                color=EMBED_COLOR,
            )
            aliases = getattr(command, "aliases", [])
            if aliases:
                embed.add_field(
                    name="Aliases",
                    value=", ".join(f"`{prefix}{a}`" for a in aliases),
                    inline=False,
                )
            await self.get_destination().send(embed=embed)

        async def send_cog_help(self, cog: Any) -> None:
            lines = [
                command_line(cmd, prefix)
                for cmd in group_commands(list(cog.get_commands())).get(
                    cog.qualified_name, []
                )
            ]
            embed = discord.Embed(
                title=f"{cog.qualified_name} commands",
                description="\n".join(lines) or "No commands in this cog.",
                color=EMBED_COLOR,
            )
            await self.get_destination().send(embed=embed)

        async def send_error_message(self, error: str) -> None:
            await self.get_destination().send(
                f"{error} Try `{prefix}help` to see everything I can do."
            )

    return SeedHelpCommand()
