"""Permission and cooldown helpers.

The decision logic (who may moderate whom, whether a cooldown has
expired) lives in plain functions that take numbers and booleans, so it
is unit-testable without Discord objects. The discord.py ``check``
factories at the bottom are thin wrappers around that logic.
"""

from __future__ import annotations

import time
from typing import Any

try:  # discord.py is a runtime dependency; the pure helpers work without it.
    from discord.ext import commands

    _HAS_DISCORD = True
except ImportError:  # pragma: no cover - exercised only in bare test envs
    commands = None  # type: ignore[assignment]
    _HAS_DISCORD = False


def can_moderate(
    *,
    actor_id: int,
    target_id: int,
    actor_top_role: int,
    target_top_role: int,
    actor_is_owner: bool = False,
    target_is_owner: bool = False,
) -> tuple[bool, str]:
    """Decide whether ``actor`` may moderate ``target``.

    Returns ``(allowed, reason)``. The reason is written for the person
    running the command, not for a log file. Role positions follow
    Discord's convention: a higher number is a higher role.
    """
    if actor_id == target_id:
        return False, "You cannot moderate yourself."
    if target_is_owner:
        return False, "The server owner cannot be moderated."
    if actor_is_owner:
        return True, ""
    if actor_top_role <= target_top_role:
        return (
            False,
            "Your highest role is not above that member's highest role, "
            "so Discord will not let you moderate them.",
        )
    return True, ""


def cooldown_remaining(
    last_used: float, per_seconds: float, now: float | None = None
) -> float:
    """Seconds left on a cooldown; ``0.0`` means the command may run."""
    if per_seconds <= 0:
        return 0.0
    current = time.monotonic() if now is None else now
    remaining = per_seconds - (current - last_used)
    return max(0.0, remaining)


def _require_discord() -> None:
    if not _HAS_DISCORD:
        raise RuntimeError(
            "discord.py is not installed; run: pip install -r requirements.txt"
        )


def owner_only() -> Any:
    """Check factory: only ids listed in OWNER_IDS may run the command."""
    _require_discord()

    async def predicate(ctx: Any) -> bool:
        owner_ids = getattr(ctx.bot.config, "owner_ids", frozenset())
        return ctx.author.id in owner_ids

    return commands.check(predicate)


def mod_only() -> Any:
    """Check factory: requires the Manage Messages permission (or owner)."""
    _require_discord()

    async def predicate(ctx: Any) -> bool:
        owner_ids = getattr(ctx.bot.config, "owner_ids", frozenset())
        if ctx.author.id in owner_ids:
            return True
        perms = getattr(ctx.author, "guild_permissions", None)
        return bool(perms and perms.manage_messages)

    return commands.check(predicate)
