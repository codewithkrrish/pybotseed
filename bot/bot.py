"""The bot class: wires config, cogs, help, and error handling together.

``run.py`` stays a thin entry point; everything that needs the bot
instance lives here so tests can construct the bot (without connecting)
and assert that cogs and commands registered correctly.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import discord
from discord.ext import commands

from bot.config import BotConfig
from bot.errors import handle_command_error
from bot.help_cmd import make_help_command

log = logging.getLogger(__name__)

COGS_PACKAGE = "bot.cogs"
COGS_DIR = Path(__file__).parent / "cogs"


def discover_cogs() -> list[str]:
    """List loadable cog modules in bot/cogs, sorted for stable order.

    Files starting with an underscore (like ``_template.py``) are
    skipped, which is how the copy-me template avoids loading itself.
    """
    names = [
        f"{COGS_PACKAGE}.{path.stem}"
        for path in sorted(COGS_DIR.glob("*.py"))
        if not path.stem.startswith("_") and path.stem != "__init__"
    ]
    return names


class SeedBot(commands.Bot):
    """pybotseed's bot. Construct with a validated BotConfig."""

    def __init__(self, config: BotConfig) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        super().__init__(
            command_prefix=commands.when_mentioned_or(config.prefix),
            intents=intents,
            help_command=make_help_command(config.prefix),
            owner_ids=set(config.owner_ids) or None,
        )
        self.config = config
        self.started_at = time.monotonic()

    @property
    def uptime_seconds(self) -> float:
        """Seconds since this bot object was created."""
        return time.monotonic() - self.started_at

    async def setup_hook(self) -> None:
        """Load cogs, then sync slash commands only if asked to."""
        to_load = list(self.config.cogs) if self.config.cogs else discover_cogs()
        for extension in to_load:
            try:
                await self.load_extension(extension)
                log.info("Loaded cog %s", extension)
            except Exception:
                # One broken cog should not take the whole bot down with
                # it — log loudly, keep the rest running.
                log.exception("Failed to load cog %s", extension)
        if self.config.sync_commands:
            synced = await self.tree.sync()
            log.info("Synced %d slash commands", len(synced))
        else:
            log.info("Slash sync skipped (set SYNC_COMMANDS=true once to sync)")

    async def on_ready(self) -> None:
        """Log identity and set the configured presence."""
        user = self.user
        log.info("Logged in as %s (id=%s)", user, getattr(user, "id", "?"))
        log.info("Config: %s", self.config.summary())
        await self.change_presence(
            activity=discord.Game(name=self.config.status_text)
        )

    async def on_command_error(
        self, ctx: commands.Context[Any], error: BaseException
    ) -> None:
        """Route every command error through the human-message handler."""
        await handle_command_error(ctx, error)

    async def on_app_command_error(
        self, interaction: discord.Interaction, error: BaseException
    ) -> None:
        """Slash-command twin of on_command_error."""
        from bot.errors import describe_error, unwrap

        message = describe_error(unwrap(error)) or "That command could not run."
        try:
            if interaction.response.is_done():
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        except discord.HTTPException:
            log.warning("Could not deliver slash-command error", exc_info=True)
