"""Everyday utility commands: ping, uptime, user/server info, avatar."""

from __future__ import annotations

import logging
import math
from datetime import timedelta
from typing import Any

import discord
from discord.ext import commands

from bot.utils import format_duration, pluralize

log = logging.getLogger(__name__)
EMBED_COLOR = 0x2B2D31


class Utility(commands.Cog):
    """Commands anyone can run."""

    def __init__(self, bot: Any) -> None:
        self.bot = bot

    @commands.hybrid_command(name="ping", description="Check the bot's latency")
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def ping(self, ctx: commands.Context[Any]) -> None:
        """Reply with the gateway latency in milliseconds."""
        latency = self.bot.latency
        # discord.py reports NaN until the first heartbeat lands; a
        # !ping in the first seconds after startup must not crash.
        if latency is None or math.isnan(latency):
            await ctx.send("Pong — still measuring, ask again in a few seconds.")
            return
        await ctx.send(f"Pong — {round(latency * 1000)}ms.")

    @commands.hybrid_command(name="uptime", description="How long the bot has been running")
    @commands.cooldown(1, 10, commands.BucketType.user)
    async def uptime(self, ctx: commands.Context[Any]) -> None:
        """Reply with how long this bot process has been up."""
        delta = timedelta(seconds=int(self.bot.uptime_seconds))
        await ctx.send(f"I have been running for {format_duration(delta)}.")

    @commands.hybrid_command(name="userinfo", description="Show details about a member")
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def userinfo(
        self, ctx: commands.Context[Any], member: discord.Member | None = None
    ) -> None:
        """Show account and server details for a member (default: you)."""
        target = member or ctx.author
        embed = discord.Embed(title=str(target), color=EMBED_COLOR)
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="User ID", value=str(target.id), inline=True)
        embed.add_field(
            name="Account created",
            value=discord.utils.format_dt(target.created_at, "R"),
            inline=True,
        )
        if isinstance(target, discord.Member) and target.joined_at:
            embed.add_field(
                name="Joined server",
                value=discord.utils.format_dt(target.joined_at, "R"),
                inline=True,
            )
            roles = [r.mention for r in target.roles if r.name != "@everyone"]
            embed.add_field(
                name=f"Roles ({len(roles)})",
                value=", ".join(roles) if roles else "None",
                inline=False,
            )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="serverinfo", description="Show details about this server")
    @commands.guild_only()
    @commands.cooldown(1, 10, commands.BucketType.guild)
    async def serverinfo(self, ctx: commands.Context[Any]) -> None:
        """Show member count, owner, and creation date for this server."""
        guild = ctx.guild
        assert guild is not None  # guild_only guarantees this
        embed = discord.Embed(title=guild.name, color=EMBED_COLOR)
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)
        embed.add_field(name="Members", value=str(guild.member_count), inline=True)
        embed.add_field(
            name="Owner", value=str(guild.owner) if guild.owner else "Unknown", inline=True
        )
        embed.add_field(
            name="Created",
            value=discord.utils.format_dt(guild.created_at, "R"),
            inline=True,
        )
        embed.add_field(
            name="Channels",
            value=pluralize(len(guild.channels), "channel"),
            inline=True,
        )
        embed.add_field(
            name="Roles", value=pluralize(len(guild.roles), "role"), inline=True
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="avatar", description="Show a member's avatar, full size")
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def avatar(
        self, ctx: commands.Context[Any], member: discord.Member | None = None
    ) -> None:
        """Post a member's avatar at full size (default: yours)."""
        target = member or ctx.author
        embed = discord.Embed(title=f"{target}'s avatar", color=EMBED_COLOR)
        embed.set_image(url=target.display_avatar.replace(size=1024).url)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="invite", description="Get an invite link for this bot")
    @commands.cooldown(1, 30, commands.BucketType.user)
    async def invite(self, ctx: commands.Context[Any]) -> None:
        """Post an OAuth invite link with the permissions this bot needs."""
        url = discord.utils.oauth_url(
            self.bot.user.id,
            permissions=discord.Permissions(
                kick_members=True,
                ban_members=True,
                manage_messages=True,
                moderate_members=True,
                send_messages=True,
                embed_links=True,
                read_message_history=True,
            ),
            scopes=("bot", "applications.commands"),
        )
        await ctx.send(f"Add me to a server: {url}")


async def setup(bot: Any) -> None:
    """discord.py extension entry point."""
    await bot.add_cog(Utility(bot))
