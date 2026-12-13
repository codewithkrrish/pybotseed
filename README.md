# pybotseed

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-2b2d31.svg)
![discord.py 2.x](https://img.shields.io/badge/discord.py-2.x-2b2d31.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-b23a48.svg)

A discord.py starter that is already a working moderation bot the
minute it logs in — not an empty skeleton you still have to fill.

I run a few Discord bots for my own servers and every new one started
the same way: an evening of copy-pasting config loading, logging, error
handling, and the same kick/ban/timeout commands from the last bot,
then fixing the same role-hierarchy bug again. pybotseed is that
evening, done once and done properly. Clone it, drop in a token, and
your server has a mod bot. Then you spend your time on the commands
that make your bot yours.

## Run it in five minutes

You need Python 3.10+ and a bot application from the
[Discord developer portal](https://discord.com/developers/applications).
On the Bot page, enable the **Server Members** and **Message Content**
privileged intents — the moderation commands need them.

```bash
git clone https://github.com/codewithkrrish/pybotseed.git
cd pybotseed
pip install -r requirements.txt
cp .env.example .env        # paste your token into .env
python run.py --check-config   # validates .env without connecting
python run.py
```

Invite the bot with the link `!invite` prints (or build one in the
portal with the `bot` and `applications.commands` scopes), then try:

```
!ping            -> Pong — 42ms.
!timeout @user 10m spamming links
!help            -> every command, grouped by cog
```

Slash versions (`/ping`, `/timeout`, ...) work too. After the first
run, set `SYNC_COMMANDS=true` for one boot so Discord registers them,
then set it back to `false`.

## What works out of the box

| Command | Who | What it does |
| --- | --- | --- |
| `!ping` | anyone | Gateway latency |
| `!uptime` | anyone | How long the bot process has been running |
| `!userinfo [@member]` | anyone | Account age, join date, roles |
| `!serverinfo` | anyone | Member count, owner, channels, roles |
| `!avatar [@member]` | anyone | Full-size avatar |
| `!invite` | anyone | OAuth link with exactly the permissions this bot uses |
| `!kick @member [reason]` | Kick Members | Kicks, DMs the reason, logs it |
| `!ban @member [reason]` | Ban Members | Bans, DMs the reason, logs it |
| `!unban <user_id> [reason]` | Ban Members | Lifts a ban |
| `!timeout @member 10m [reason]` | Moderate Members | `10m`, `2h`, `1d`, `1h30m` all parse |
| `!untimeout @member` | Moderate Members | Removes a timeout |
| `!clear 25` | Manage Messages | Deletes 1–200 messages, self-cleans its reply |
| `!slowmode 30s` | Manage Channels | Sets slowmode; `0s` turns it off |
| `!help [command]` | anyone | Grouped help; per-command usage and aliases |

The moderation commands are guarded properly, because the naive
versions bite: nobody can moderate themselves or the server owner,
nobody can moderate a member whose top role is at or above their own,
and if the bot's role sits too low you get told that in plain words
instead of a silent `Forbidden` traceback. Every action can mirror to
a mod-log channel (`MOD_LOG_CHANNEL_ID`).

## The parts you would have written anyway

- **Config that fails usefully.** `.env` loading with no extra
  dependency. If three things are wrong, startup lists all three —
  not one error per restart. `python run.py --check-config` validates
  without connecting, and the token never appears in logs or reprs.
- **Error replies for humans.** Cooldowns, missing permissions, bad
  arguments, members who do not exist — each gets one sentence saying
  what to do next. Unknown commands stay silent. Real bugs go to the
  log with a traceback; chat never sees one.
- **Logging that survives restarts.** Timestamped console output plus
  a rotating file log (5 MB × 3). A read-only disk degrades to
  console-only instead of crashing the bot.
- **Cogs that load themselves.** Every `.py` file in `bot/cogs/`
  loads at startup in sorted order. One broken cog logs loudly and
  the rest of the bot keeps running.
- **Tests that need no token.** Config, duration parsing, hierarchy
  rules, error wording, and help formatting are pure functions with a
  pytest suite, plus a smoke test that builds the real bot offline,
  loads the cogs, and checks every command registered.

## Configuration

All settings live in `.env` (see `.env.example` for the commented
version). Real environment variables win over the file, which is what
you want in Docker or on a host panel.

| Variable | Default | Meaning |
| --- | --- | --- |
| `DISCORD_TOKEN` | — (required) | Bot token from the developer portal |
| `PREFIX` | `!` | Prefix for text commands (slash always works) |
| `OWNER_IDS` | empty | Comma-separated user IDs that bypass mod checks |
| `MOD_LOG_CHANNEL_ID` | empty | Channel that receives moderation embeds |
| `STATUS_TEXT` | `pybotseed \| !help` | "Playing ..." status |
| `LOG_LEVEL` | `INFO` | DEBUG / INFO / WARNING / ERROR / CRITICAL |
| `LOG_FILE` | `logs/pybotseed.log` | Rotating log path; blank = console only |
| `SYNC_COMMANDS` | `false` | Sync slash commands on this boot |
| `COGS` | empty | Pin the cog list, e.g. `bot.cogs.utility` |

## Project structure

```
pybotseed/
├── run.py                  entry point: flags, exit codes, plain errors
├── bot/
│   ├── bot.py              SeedBot: cog loading, presence, error hooks
│   ├── config.py           .env parsing + validation (pure, tested)
│   ├── checks.py           hierarchy + cooldown logic (pure, tested)
│   ├── errors.py           exception -> human sentence mapping
│   ├── help_cmd.py         grouped embed help command
│   ├── logging_setup.py    console + rotating file logging
│   ├── utils.py            durations, chunking, truncation (pure, tested)
│   └── cogs/
│       ├── utility.py      ping, uptime, userinfo, serverinfo, avatar, invite
│       ├── moderation.py   kick, ban, unban, timeout, clear, slowmode
│       └── _template.py    copy-me starting point for your own cog
├── tests/                  pytest suite — runs with no token, no network
├── Dockerfile              non-root image; token passed at runtime
└── .env.example            every setting, commented
```

## Adding your own cog

Copy `bot/cogs/_template.py` to `bot/cogs/mycog.py`, rename the class,
write commands with `@commands.hybrid_command` so they work as both
`!mycmd` and `/mycmd`, restart. Files starting with `_` are never
loaded, which is why the template can live in the same folder. If a
command can fail in a way a user should understand, raise or return
plain text — the global error handler already covers cooldowns,
permissions, and bad arguments for you.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The suite covers config validation (including "report every problem
at once"), duration parsing edge cases (`1h banana` must not become
1h), hierarchy decisions, error-message wording, help grouping, and
the offline cog-load smoke test.

## Docker

```bash
docker build -t pybotseed .
docker run --env-file .env pybotseed
```

The image runs as a non-root user and the token is only ever passed
at runtime — it is never baked into a layer.

## Limitations

Honest ones, so you can decide if this fits:

- No database. Uptime and cooldowns live in memory and reset on
  restart. That is fine for a mod bot; add your own storage layer in
  a cog when you need persistence.
- Moderation history is the mod-log channel, not a queryable record.
  If you need case numbers and appeals, that is a bigger bot — this
  starter gives you the guarded commands to build it on.
- Prefix commands need the Message Content intent, which Discord
  gates behind approval once a bot passes 100 servers. Slash commands
  keep working either way, which is why every command is hybrid.
- One process, one bot. No sharding setup — if you outgrow that, you
  have outgrown a starter template too.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Krrish.

Built by [Krrish](https://github.com/codewithkrrish). If pybotseed
saved you the copy-paste evening, a star helps other bot builders
find it.
