"""Duration parsing, chunking, and the other pure helpers."""

from __future__ import annotations

from datetime import timedelta

import pytest

from bot.utils import chunk_text, format_duration, parse_duration, pluralize, truncate


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("30s", timedelta(seconds=30)),
        ("10m", timedelta(minutes=10)),
        ("2h", timedelta(hours=2)),
        ("1d", timedelta(days=1)),
        ("1h30m", timedelta(hours=1, minutes=30)),
        (" 5M ", timedelta(minutes=5)),
    ],
)
def test_parse_duration_valid(text: str, expected: timedelta) -> None:
    assert parse_duration(text) == expected


@pytest.mark.parametrize(
    "text", ["", "0m", "banana", "10", "1h banana", "-5m", "1.5h", "h30"]
)
def test_parse_duration_rejects_garbage(text: str) -> None:
    assert parse_duration(text) is None


def test_format_duration() -> None:
    assert format_duration(timedelta(seconds=45)) == "45s"
    assert format_duration(timedelta(minutes=5)) == "5m"
    assert format_duration(timedelta(hours=2, minutes=5)) == "2h 5m"
    assert format_duration(timedelta(days=1, hours=3)) == "1d 3h"
    assert format_duration(timedelta(0)) == "0s"


def test_truncate() -> None:
    assert truncate("hello", 10) == "hello"
    assert truncate("hello world", 8) == "hello w…"
    assert truncate("hello", 1) == "…"
    with pytest.raises(ValueError):
        truncate("hello", 0)


def test_chunk_text_prefers_newlines() -> None:
    text = "line one\nline two\nline three"
    chunks = chunk_text(text, size=12)
    assert chunks == ["line one", "line two", "line three"]


def test_chunk_text_hard_cuts_long_lines() -> None:
    chunks = chunk_text("x" * 25, size=10)
    assert [len(c) for c in chunks] == [10, 10, 5]


def test_chunk_text_empty() -> None:
    assert chunk_text("") == []
    with pytest.raises(ValueError):
        chunk_text("abc", size=0)


def test_pluralize() -> None:
    assert pluralize(1, "message") == "1 message"
    assert pluralize(0, "message") == "0 messages"
    assert pluralize(3, "child", "children") == "3 children"
