# Claude Watch

Command handler + Telegram bot scaffolding for controlling and monitoring multiple Claude Code sessions running inside tmux.

## What it does

- `/claude <session> last` → fetch the most recent "you vs Claude" exchange.
- `/claude <session> send <prompt>` → send a prompt, wait for Claude's reply, and relay it over Telegram.
- `/claude <session> status` → show the resolved tmux target + last prompt seen.
- Shortcut commands `/claude_status`, `/claude_last`, `/claude_send` are exposed via the Telegram command menu so you can tap instead of typing (they still require the session name, and `claude_send` also needs the prompt text).
- Background watcher (enabled by default) checks all tmux sessions every few minutes; if any Claude pane is waiting for user input (e.g., presenting options), it pings you on Telegram with the session name and the pending question.
- Auto-discovery expects each tmux session that hosts Claude to contain a pane titled exactly `claude`. `/claude jukebox …` will locate pane `claude` inside session `jukebox`; if none exists, the bot replies that no Claude pane was found. You can still add manual overrides under `sessions`.

## Setup

1. `cp claude_watch/config.sample.yaml claude_watch/config.yaml` and edit:
   - `telegram.bot_token` – token from the dedicated Claude command bot.
   - `telegram.allowed_user_ids` – your Telegram user id (use @@userinfobot to get it)
   - `watcher` – tweak polling interval, disable the watcher entirely, or override the chat IDs it should message.
   - Optional `sessions` overrides if you want fixed aliases → `session:window.pane` targets.
   - Optional tmux socket path.
2. `pip install -r claude_watch/requirements.txt` (ideally inside a venv).
3. Run: `CLAUDE_WATCH_CONFIG=claude_watch/config.yaml python -m claude_watch.bot`
   - Use `/opt/homebrew/opt/python@3.11/bin/python3.11` if you rely on that interpreter.

## Command syntax

```
/claude <session> last
/claude <session> status
/claude <session> send <prompt text>
```

`send` waits for a new exchange to appear (polling the pane) and responds with Claude's output. Make sure each tmux session you target has a pane titled `claude`; otherwise the bot will report that no Claude pane exists.

## Background watcher alerts

The watcher runs inside the same Telegram bot process. Every `watcher.interval_seconds` (default 300 seconds) it:

1. Calls `tmux list-panes` to enumerate every session/window.
2. Filters panes whose window name is exactly `claude`.
3. Captures each pane and parses every Claude/user message, even if the latest exchange is "dangling" (e.g., Claude asked something and you're still deciding).
4. If Claude's most recent message looks like it's waiting on you—heuristics look for multiple numbered/bulleted options or phrases like "What would you like to do?"—the bot sends that response + the session name to every chat ID in `watcher.chat_ids` (falling back to `telegram.allowed_user_ids`).
5. The alert includes a ready-to-use hint: `/claude <session> send <message>` so you can answer directly from Telegram.

Alerts are de-duplicated per session; once you reply in tmux and Claude produces a new response, the watcher resets and future prompts can trigger another notification. Disable the behavior entirely by setting `watcher.enabled: false`.

Extend as needed (e.g., `/claude list`, log tailing, push notifications) using the same scaffolding.
