"""Hierarchy decisions and human error messages, without Discord objects."""

from __future__ import annotations

from bot.checks import can_moderate, cooldown_remaining
from bot.errors import describe_error, unwrap


def test_higher_role_can_moderate() -> None:
    allowed, _ = can_moderate(
        actor_id=1, target_id=2, actor_top_role=10, target_top_role=5
    )
    assert allowed


def test_equal_or_lower_role_is_blocked() -> None:
    for actor_role in (5, 4):
        allowed, reason = can_moderate(
            actor_id=1, target_id=2, actor_top_role=actor_role, target_top_role=5
        )
        assert not allowed
        assert "highest role" in reason


def test_cannot_moderate_self_or_owner() -> None:
    allowed, reason = can_moderate(
        actor_id=1, target_id=1, actor_top_role=99, target_top_role=1
    )
    assert not allowed and "yourself" in reason
    allowed, reason = can_moderate(
        actor_id=1, target_id=2, actor_top_role=99, target_top_role=1,
        target_is_owner=True,
    )
    assert not allowed and "owner" in reason


def test_owner_can_moderate_anyone_but_owner() -> None:
    allowed, _ = can_moderate(
        actor_id=1, target_id=2, actor_top_role=0, target_top_role=99,
        actor_is_owner=True,
    )
    assert allowed


def test_cooldown_remaining() -> None:
    assert cooldown_remaining(last_used=100.0, per_seconds=10, now=105.0) == 5.0
    assert cooldown_remaining(last_used=100.0, per_seconds=10, now=111.0) == 0.0
    assert cooldown_remaining(last_used=100.0, per_seconds=0, now=100.0) == 0.0


class CommandOnCooldown(Exception):
    def __init__(self, retry_after: float) -> None:
        self.retry_after = retry_after


class MissingPermissions(Exception):
    def __init__(self, missing_permissions: list[str]) -> None:
        self.missing_permissions = missing_permissions


class CommandNotFound(Exception):
    pass


class CommandInvokeError(Exception):
    def __init__(self, original: BaseException) -> None:
        self.original = original


def test_cooldown_message_rounds_up() -> None:
    assert "3s" in (describe_error(CommandOnCooldown(2.4)) or "")


def test_missing_permissions_are_named() -> None:
    message = describe_error(MissingPermissions(["kick_members"])) or ""
    assert "Kick Members" in message


def test_unknown_command_stays_silent() -> None:
    assert describe_error(CommandNotFound()) is None


def test_unexpected_error_gets_generic_message() -> None:
    message = describe_error(RuntimeError("boom")) or ""
    assert "Something went wrong" in message
    assert "boom" not in message  # internals never leak to chat


def test_unwrap_peels_invoke_wrapper() -> None:
    inner = MissingPermissions(["ban_members"])
    assert unwrap(CommandInvokeError(inner)) is inner
