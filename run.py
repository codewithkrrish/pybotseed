#!/usr/bin/env python3
"""Entry point for pybotseed.

Usage:
    python run.py                start the bot
    python run.py --check-config validate .env and exit (no connection)

Exit codes: 0 clean shutdown / config OK, 2 bad configuration,
3 Discord rejected the login. Users never see a traceback unless they
ask for one with --debug; the details always land in the log.
"""

from __future__ import annotations

import argparse
import logging
import sys

from bot.config import ConfigError, load_config
from bot.logging_setup import setup_logging

EXIT_OK = 0
EXIT_CONFIG = 2
EXIT_LOGIN = 3


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line flags."""
    parser = argparse.ArgumentParser(
        prog="pybotseed", description="Run the pybotseed Discord bot."
    )
    parser.add_argument(
        "--check-config",
        action="store_true",
        help="validate configuration and exit without connecting",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="show tracebacks and DEBUG logs (for development)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Load config, start the bot, and translate failures into plain text."""
    args = parse_args(argv)

    try:
        config = load_config()
    except ConfigError as exc:
        print("pybotseed cannot start yet — fix these first:", file=sys.stderr)
        for problem in exc.problems:
            print(f"  - {problem}", file=sys.stderr)
        return EXIT_CONFIG

    setup_logging(
        level="DEBUG" if args.debug else config.log_level,
        log_file=config.log_file,
    )
    log = logging.getLogger("pybotseed")

    if args.check_config:
        print(f"Configuration OK. {config.summary()}")
        return EXIT_OK

    # Imported after config checks so --check-config works even before
    # `pip install -r requirements.txt` has been run.
    try:
        import discord
    except ImportError:
        print(
            "discord.py is not installed. Run: pip install -r requirements.txt",
            file=sys.stderr,
        )
        return EXIT_CONFIG

    from bot.bot import SeedBot

    bot = SeedBot(config)
    try:
        bot.run(config.token, log_handler=None)
    except discord.LoginFailure:
        log.error("Discord rejected the token")
        print(
            "Discord rejected DISCORD_TOKEN. Check that you pasted the "
            "bot token (not the client secret) and that it has not been "
            "reset in the developer portal.",
            file=sys.stderr,
        )
        return EXIT_LOGIN
    except KeyboardInterrupt:
        log.info("Shutting down (Ctrl+C)")
        return EXIT_OK
    except Exception:
        if args.debug:
            raise
        log.exception("Bot crashed")
        print(
            "The bot hit an unexpected error and stopped. "
            "The traceback is in the log file.",
            file=sys.stderr,
        )
        return 1
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
