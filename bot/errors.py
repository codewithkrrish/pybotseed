"""Turn exceptions into replies a normal person can act on.

``describe_error`` is pure: it looks at the exception's class name and
the attributes discord.py attaches (``retry_after``, ``missing_permissions``
and friends), so tests can feed it tiny stand-in exceptions without a
gateway connection. ``handle_command_error`` is the runtime half that
sends the message and logs anything unexpected with its traceback —
users see one sentence, the log keeps the details.
"""

from __future__ import annotations

import logging
import math
from typing import Any

log = logging.getLogger(__name__)

# Errors where saying nothing is the right answer: someone typed a
# command that does not exist, or a check failed silently by design.
SILENT_ERRORS = {"CommandNotFound", "CheckFailure"}


def _format_permissions(names: Any) -> str:
    pretty = [str(name).replace("_", " ").title() for name in names or []]
    return ", ".join(pretty) if pretty else "the required permission"


def describe_error(error: BaseException) -> str | None:
    """Return a user-facing message for ``error``, or None to stay silent."""
    name = type(error).__name__

    if name in SILENT_ERRORS:
        return None
    if name == "CommandOnCooldown":
        retry = float(getattr(error, "retry_after", 0.0) or 0.0)
        # Round up: "try again in 2s" at 2.4s remaining just earns
        # the user a second cooldown message.
        seconds = max(1, math.ceil(retry))
        return f"Slow down a little — try again in {seconds}s."
    if name == "MissingPermissions":
        perms = _format_permissions(getattr(error, "missing_permissions", []))
        return f"You need the {perms} permission to use that command."
    if name == "BotMissingPermissions":
        perms = _format_permissions(getattr(error, "missing_permissions", []))
        return (
            f"I am missing the {perms} permission, so I cannot do that "
            "yet. A server admin can grant it in my role settings."
        )
    if name == "MissingRequiredArgument":
        param = getattr(error, "param", None)
        param_name = getattr(param, "name", "a value")
        return (
            f"That command needs one more thing: `{param_name}`. "
            "Try `!help` for the exact format."
        )
    if name == "BadArgument":
        detail = str(error).strip()
        return detail or "One of those arguments does not look right. Check `!help` for the format."
    if name == "MemberNotFound":
        return "I could not find that member in this server."
    if name == "UserNotFound":
        return "I could not find that user."
    if name == "ChannelNotFound":
        return "I could not find that channel."
    if name == "NoPrivateMessage":
        return "That command only works inside a server, not in DMs."
    if name == "PrivateMessageOnly":
        return "That command only works in DMs."
    if name == "DisabledCommand":
        return "That command is turned off right now."
    if name == "TooManyArguments":
        return "That command got more arguments than it expects. Check `!help` for the format."
    if name == "MaxConcurrencyReached":
        return "That command is already running — give it a moment to finish."
    if name in {"Forbidden", "HTTPException"}:
        return (
            "Discord would not let me do that. It is usually a role "
            "or permission issue on my side."
        )

    return "Something went wrong running that command. The details are in the bot log."


def unwrap(error: BaseException) -> BaseException:
    """Peel discord.py's CommandInvokeError wrapper off the real cause."""
    current = error
    seen: set[int] = set()
    while type(current).__name__ == "CommandInvokeError" and id(current) not in seen:
        seen.add(id(current))
        original = getattr(current, "original", None)
        if not isinstance(original, BaseException):
            break
        current = original
    return current


async def handle_command_error(ctx: Any, error: BaseException) -> None:
    """Runtime handler wired into the bot's on_command_error hook."""
    real = unwrap(error)
    message = describe_error(real)
    if message is None:
        return
    known = type(real).__name__ not in {"CommandInvokeError"} and not message.startswith(
        "Something went wrong"
    )
    if not known:
        log.exception(
            "Unhandled error in command %r", getattr(ctx, "command", None)
        )
    try:
        await ctx.send(message)
    except Exception:  # The channel may be gone or read-only; the log has it.
        log.warning("Could not deliver error message to channel", exc_info=True)
