"""Small pure helpers shared by the cogs.

Nothing here imports discord.py. Keeping the fiddly parsing and
formatting logic in plain functions means it can be tested in
milliseconds without a bot token or a fake gateway.
"""

from __future__ import annotations

import re
from datetime import timedelta

MAX_MESSAGE_LENGTH = 2000
MAX_TIMEOUT = timedelta(days=28)  # Discord's hard cap on timeouts.
_DURATION_PART = re.compile(r"(\d+)\s*(d|h|m|s)", re.IGNORECASE)
_UNIT_SECONDS = {"d": 86_400, "h": 3_600, "m": 60, "s": 1}


def parse_duration(text: str) -> timedelta | None:
    """Parse a compact duration like ``10m``, ``2h``, or ``1h30m``.

    Returns ``None`` for anything that is not a clean sequence of
    number+unit parts, so callers can answer with a usage hint instead
    of guessing what the user meant. Zero-length durations are also
    rejected — a 0-minute timeout is always a typo.
    """
    cleaned = text.strip().lower()
    if not cleaned:
        return None
    total_seconds = 0
    position = 0
    for match in _DURATION_PART.finditer(cleaned):
        # Reject gaps: "1h banana 30m" must not silently become 1h30m.
        if match.start() != position:
            return None
        total_seconds += int(match.group(1)) * _UNIT_SECONDS[match.group(2)]
        position = match.end()
    if position != len(cleaned) or total_seconds <= 0:
        return None
    return timedelta(seconds=total_seconds)


def format_duration(delta: timedelta) -> str:
    """Render a timedelta the way a person would say it: ``2h 5m``."""
    total = int(delta.total_seconds())
    if total < 60:
        return f"{total}s"
    days, total = divmod(total, 86_400)
    hours, total = divmod(total, 3_600)
    minutes, seconds = divmod(total, 60)
    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if seconds and not days and not hours:
        parts.append(f"{seconds}s")
    return " ".join(parts) or "0s"


def truncate(text: str, limit: int) -> str:
    """Cut ``text`` to at most ``limit`` chars, marking the cut with …."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    if len(text) <= limit:
        return text
    if limit == 1:
        return "…"
    return text[: limit - 1].rstrip() + "…"


def chunk_text(text: str, size: int = MAX_MESSAGE_LENGTH) -> list[str]:
    """Split long text into Discord-sized chunks.

    Prefers breaking on newlines so code blocks and lists stay readable;
    falls back to a hard cut when a single line is longer than ``size``.
    """
    if size < 1:
        raise ValueError("size must be at least 1")
    if not text:
        return []
    chunks: list[str] = []
    remaining = text
    while len(remaining) > size:
        cut = remaining.rfind("\n", 0, size + 1)
        if cut <= 0:
            cut = size
            chunks.append(remaining[:cut])
            remaining = remaining[cut:]
        else:
            chunks.append(remaining[:cut])
            remaining = remaining[cut + 1 :]
    if remaining:
        chunks.append(remaining)
    return chunks


def pluralize(count: int, singular: str, plural: str | None = None) -> str:
    """``pluralize(1, "message")`` -> ``"1 message"``; 2 -> ``"2 messages"``."""
    word = singular if count == 1 else (plural or singular + "s")
    return f"{count} {word}"
