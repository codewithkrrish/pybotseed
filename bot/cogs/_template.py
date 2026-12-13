"""Copy-me cog template. Files starting with _ are never auto-loaded.

To use it: copy this file to a new name in this folder (no underscore),
rename the class, and write your commands. Restart the bot and the new
cog is live — there is no registry to update.
"""

from __future__ import annotations

from typing import Any

from discord.ext import commands


class Template(commands.Cog):
    """Describe what this cog is for; the line shows in !help."""

    def __init__(self, bot: Any) -> None:
        self.bot = bot

    @commands.hybrid_command(name="hello", description="Say hello back")
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def hello(self, ctx: commands.Context[Any]) -> None:
        """Reply with a greeting. Replace this with your own command."""
        await ctx.send(f"Hello, {ctx.author.mention}.")


async def setup(bot: Any) -> None:
    """discord.py extension entry point — every cog needs one."""
    await bot.add_cog(Template(bot))
