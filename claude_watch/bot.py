import asyncio
import logging

from telegram import BotCommand, Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

from .config import load_config
from .session_manager import SessionManager
from .watcher import schedule_watcher

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s %(name)s: %(message)s")
LOGGER = logging.getLogger("claude_watch")


def is_authorized(update: Update, config) -> bool:
    user_id = update.effective_user.id if update.effective_user else None
    allowed = config.get("telegram", {}).get("allowed_user_ids", [])
    return user_id in allowed


async def claude_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    manager: SessionManager,
    config,
    forced_action: str | None = None,
):
    if not is_authorized(update, config):
        await update.message.reply_text("Unauthorized")
        return

    if forced_action:
        if not context.args:
            await update.message.reply_text(f"Usage: /claude_{forced_action} <session>" + (" <prompt>" if forced_action == "send" else ""))
            return
        session_key = context.args[0]
        action = forced_action
        prompt = " ".join(context.args[1:]).strip()
    else:
        if not context.args or len(context.args) < 2:
            await update.message.reply_text("Usage: /claude <session> <last|send|status> [prompt]")
            return
        session_key = context.args[0]
        action = context.args[1]
        prompt = " ".join(context.args[2:]).strip()

    if action == "send" and not prompt:
        await update.message.reply_text("Usage: /claude <session> send <prompt>")
        return

    try:
        session = manager.get_session(session_key)
    except Exception as exc:
        await update.message.reply_text(f"Unable to resolve tmux session '{session_key}': {exc}")
        return

    if action == "last":
        exchange = session.get_last_exchange()
        if not exchange:
            await update.message.reply_text("No exchange found yet.")
            return
        await update.message.reply_text(f"Last prompt:\n{exchange.prompt}\n\nClaude:\n{exchange.response}")
        return

    if action == "status":
        try:
            exchange = session.get_last_exchange()
            last_prompt = exchange.prompt if exchange else "(none)"
            await update.message.reply_text(
                f"Session: {session_key}\nTarget: {session.target}\nLast prompt: {last_prompt}"
            )
        except Exception as exc:
            await update.message.reply_text(f"Failed to read status: {exc}")
        return

    if action == "send":
        if not prompt:
            await update.message.reply_text("Usage: /claude <session> send <prompt>")
            return
        timeout = config.get("options", {}).get("response_timeout_seconds", 180)
        poll_interval = config.get("options", {}).get("poll_interval_seconds", 2)
        await update.message.reply_text(f"Sending to {session_key}…")
        loop = asyncio.get_running_loop()
        try:
            exchange = await loop.run_in_executor(
                None,
                session.send_prompt_and_wait,
                prompt,
                timeout,
                poll_interval,
            )
            await update.message.reply_text(f"Claude replied:\n{exchange.response}")
        except Exception as exc:
            await update.message.reply_text(f"Error waiting for response: {exc}")
        return

    await update.message.reply_text("Unknown action. Use last, status, or send.")


async def _post_init(application):
    commands = [
        BotCommand("claude", "Interact with Claude sessions: /claude <session> <last|status|send>"),
        BotCommand("claude_status", "Shortcut for /claude <session> status"),
        BotCommand("claude_last", "Shortcut for /claude <session> last"),
        BotCommand("claude_send", "Shortcut for /claude <session> send <prompt>"),
    ]
    await application.bot.set_my_commands(commands)


def main():
    config = load_config()
    manager = SessionManager(config)
    token = config.get("telegram", {}).get("bot_token")
    if not token:
        raise RuntimeError("Telegram bot token missing in config")

    application = ApplicationBuilder().token(token).build()
    application.post_init = _post_init
    schedule_watcher(application, manager, config)

    async def base_handler(update, context):
        await claude_command(update, context, manager=manager, config=config)

    async def status_handler(update, context):
        await claude_command(update, context, manager=manager, config=config, forced_action="status")

    async def last_handler(update, context):
        await claude_command(update, context, manager=manager, config=config, forced_action="last")

    async def send_handler(update, context):
        await claude_command(update, context, manager=manager, config=config, forced_action="send")

    application.add_handler(CommandHandler("claude", base_handler))
    application.add_handler(CommandHandler("claude_status", status_handler))
    application.add_handler(CommandHandler("claude_last", last_handler))
    application.add_handler(CommandHandler("claude_send", send_handler))

    application.run_polling()


if __name__ == "__main__":
    main()
