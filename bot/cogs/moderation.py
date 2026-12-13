"""Moderation commands with role-hierarchy checks and a mod log.

Every action goes through the same three gates before anything happens:
the actor's Discord permission, the role hierarchy (nobody moderates
someone at or above their own top role), and the bot's own hierarchy
position. The target gets a DM with the reason where Discord allows it,
and the action is mirrored to MOD_LOG_CHANNEL_ID when one is set.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

import discord
from discord.ext import commands

from bot.checks import can_moderate
from bot.utils import MAX_TIMEOUT, format_duration, parse_duration, pluralize

log = logging.getLogger(__name__)
EMBED_COLOR = 0xB23A48
MAX_CLEAR = 200
DEFAULT_REASON = "No reason given"


class Moderation(commands.Cog):
    """Kick, ban, timeout, clear, and slowmode — with guardrails."""

    def __init__(self, bot: Any) -> None:
        self.bot = bot

    async def _guard(
        self, ctx: commands.Context[Any], target: discord.Member
    ) -> bool:
        """Run hierarchy checks; send the reason and return False if blocked."""
        guild = ctx.guild
        assert guild is not None
        allowed, reason = can_moderate(
            actor_id=ctx.author.id,
            target_id=target.id,
            actor_top_role=ctx.author.top_role.position
            if isinstance(ctx.author, discord.Member)
            else 0,
            target_top_role=target.top_role.position,
            actor_is_owner=ctx.author.id == guild.owner_id,
            target_is_owner=target.id == guild.owner_id,
        )
        if not allowed:
            await ctx.send(reason)
            return False
        me = guild.me
        if me is not None and target.top_role.position >= me.top_role.position:
            await ctx.send(
                "That member's top role is at or above mine, so Discord "
                "will not let me moderate them. Move my role higher and "
                "try again."
            )
            return False
        return True

    async def _dm_target(
        self, target: discord.abc.User, guild_name: str, action: str, reason: str
    ) -> None:
        """Best-effort DM; closed DMs are normal, never an error."""
        try:
            await target.send(
                f"You were {action} from **{guild_name}**. Reason: {reason}"
            )
        except (discord.Forbidden, discord.HTTPException):
            log.info("Could not DM %s about %s", target, action)

    async def _mod_log(
        self,
        ctx: commands.Context[Any],
        action: str,
        target: discord.abc.User,
        reason: str,
        extra: str = "",
    ) -> None:
        """Mirror the action to the configured mod-log channel, if any."""
        channel_id = getattr(self.bot.config, "mod_log_channel_id", None)
        if not channel_id or ctx.guild is None:
            return
        channel = ctx.guild.get_channel(channel_id)
        if not isinstance(channel, discord.TextChannel):
            log.warning("MOD_LOG_CHANNEL_ID %s is not a text channel", channel_id)
            return
        embed = discord.Embed(title=f"{action}: {target}", color=EMBED_COLOR)
        embed.add_field(name="Moderator", value=str(ctx.author), inline=True)
        embed.add_field(name="Reason", value=reason, inline=False)
        if extra:
            embed.add_field(name="Details", value=extra, inline=False)
        try:
            await channel.send(embed=embed)
        except discord.HTTPException:
            log.warning("Could not write to mod log", exc_info=True)

    @commands.hybrid_command(name="kick", description="Kick a member from the server")
    @commands.guild_only()
    @commands.has_permissions(kick_members=True)
    @commands.bot_has_permissions(kick_members=True)
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def kick(
        self,
        ctx: commands.Context[Any],
        member: discord.Member,
        *,
        reason: str | None = None,
    ) -> None:
        """Kick a member. Usage: !kick @member [reason]"""
        reason = reason or DEFAULT_REASON
        if not await self._guard(ctx, member):
            return
        await self._dm_target(member, ctx.guild.name, "kicked", reason)
        await member.kick(reason=f"{ctx.author}: {reason}")
        await self._mod_log(ctx, "Kick", member, reason)
        await ctx.send(f"Kicked {member}. Reason: {reason}")

    @commands.hybrid_command(name="ban", description="Ban a member from the server")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def ban(
        self,
        ctx: commands.Context[Any],
        member: discord.Member,
        *,
        reason: str | None = None,
    ) -> None:
        """Ban a member. Usage: !ban @member [reason]"""
        reason = reason or DEFAULT_REASON
        if not await self._guard(ctx, member):
            return
        await self._dm_target(member, ctx.guild.name, "banned", reason)
        await member.ban(reason=f"{ctx.author}: {reason}", delete_message_days=0)
        await self._mod_log(ctx, "Ban", member, reason)
        await ctx.send(f"Banned {member}. Reason: {reason}")

    @commands.hybrid_command(name="unban", description="Lift a ban by user ID")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def unban(
        self,
        ctx: commands.Context[Any],
        user_id: int,
        *,
        reason: str | None = None,
    ) -> None:
        """Unban a user by ID. Usage: !unban 123456789 [reason]"""
        reason = reason or DEFAULT_REASON
        try:
            user = await self.bot.fetch_user(user_id)
            await ctx.guild.unban(user, reason=f"{ctx.author}: {reason}")
        except discord.NotFound:
            await ctx.send("That user is not banned here (or the ID is wrong).")
            return
        await self._mod_log(ctx, "Unban", user, reason)
        await ctx.send(f"Unbanned {user}. Reason: {reason}")

    @commands.hybrid_command(name="timeout", description="Timeout a member (e.g. 10m, 2h, 1d)")
    @commands.guild_only()
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def timeout(
        self,
        ctx: commands.Context[Any],
        member: discord.Member,
        duration: str,
        *,
        reason: str | None = None,
    ) -> None:
        """Timeout a member. Usage: !timeout @member 10m [reason]"""
        reason = reason or DEFAULT_REASON
        parsed = parse_duration(duration)
        if parsed is None:
            await ctx.send(
                "I could not read that duration. Use forms like `10m`, "
                "`2h`, `1d`, or `1h30m`."
            )
            return
        if parsed > MAX_TIMEOUT:
            await ctx.send(
                f"Discord caps timeouts at {format_duration(MAX_TIMEOUT)}; "
                f"that duration is longer."
            )
            return
        if not await self._guard(ctx, member):
            return
        await member.timeout(parsed, reason=f"{ctx.author}: {reason}")
        await self._dm_target(
            member,
            ctx.guild.name,
            f"timed out for {format_duration(parsed)}",
            reason,
        )
        await self._mod_log(
            ctx, "Timeout", member, reason, extra=format_duration(parsed)
        )
        await ctx.send(
            f"Timed out {member} for {format_duration(parsed)}. Reason: {reason}"
        )

    @commands.hybrid_command(name="untimeout", description="Remove a member's timeout")
    @commands.guild_only()
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def untimeout(
        self,
        ctx: commands.Context[Any],
        member: discord.Member,
        *,
        reason: str | None = None,
    ) -> None:
        """Remove a timeout. Usage: !untimeout @member [reason]"""
        reason = reason or DEFAULT_REASON
        if not await self._guard(ctx, member):
            return
        await member.timeout(None, reason=f"{ctx.author}: {reason}")
        await self._mod_log(ctx, "Timeout removed", member, reason)
        await ctx.send(f"Removed the timeout on {member}.")

    @commands.hybrid_command(name="clear", description="Delete recent messages in this channel")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True)
    @commands.cooldown(1, 10, commands.BucketType.channel)
    async def clear(self, ctx: commands.Context[Any], amount: int) -> None:
        """Delete 1-200 recent messages. Usage: !clear 25"""
        if amount < 1 or amount > MAX_CLEAR:
            await ctx.send(f"Give me a number between 1 and {MAX_CLEAR}.")
            return
        deleted = await ctx.channel.purge(limit=amount + 1)  # +1: the command itself
        removed = max(0, len(deleted) - 1)
        note = await ctx.send(f"Deleted {pluralize(removed, 'message')}.")
        await note.delete(delay=5)

    @commands.hybrid_command(name="slowmode", description="Set this channel's slowmode")
    @commands.guild_only()
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    @commands.cooldown(1, 10, commands.BucketType.channel)
    async def slowmode(
        self, ctx: commands.Context[Any], duration: str | None = None
    ) -> None:
        """Set slowmode (0s turns it off). Usage: !slowmode 30s"""
        if duration is None or duration.strip() in {"0", "0s", "off"}:
            parsed = timedelta(0)
        else:
            parsed = parse_duration(duration)
            if parsed is None:
                await ctx.send(
                    "I could not read that duration. Use `30s`, `5m`, or `0s` to turn slowmode off."
                )
                return
        seconds = int(parsed.total_seconds())
        if seconds > 21_600:  # Discord's slowmode ceiling is 6 hours.
            await ctx.send("Slowmode maxes out at 6h on Discord.")
            return
        await ctx.channel.edit(slowmode_delay=seconds)
        if seconds == 0:
            await ctx.send("Slowmode is off for this channel.")
        else:
            await ctx.send(f"Slowmode set to {format_duration(parsed)} for this channel.")


async def setup(bot: Any) -> None:
    """discord.py extension entry point."""
    await bot.add_cog(Moderation(bot))
