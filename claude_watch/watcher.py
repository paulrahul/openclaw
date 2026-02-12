import logging
import re
from typing import Dict, List, Optional

from telegram.ext import ContextTypes

from .claude_parser import Message
from .session_manager import SessionManager
from .tmux_utils import list_panes

LOGGER = logging.getLogger("claude_watch")
_OPTION_LINE = re.compile(r"^\s*(?:\d+[\.)\:-]|[a-z]\)|[-*•])\s+")
_WAITING_PHRASES = [
    "what would you like",
    "choose an option",
    "select an option",
    "which option",
    "let me know",
    "how should i proceed",
    "need your input",
    "ready when you are",
]
_DEFAULT_MAX_MESSAGE_CHARS = 3500


def schedule_watcher(application, manager: SessionManager, config: dict):
    watcher_cfg = (config or {}).get("watcher") or {}
    if watcher_cfg.get("enabled", True) is False:
        LOGGER.info("Claude watcher disabled via config")
        return

    interval = watcher_cfg.get("interval_seconds", 300)
    first_run = watcher_cfg.get("initial_delay_seconds", min(30, interval))
    state: Dict[str, str] = {}
    job_queue = application.job_queue

    async def job_callback(context: ContextTypes.DEFAULT_TYPE):
        await monitor_claude_sessions(context, manager, config, watcher_cfg, state)

    job_queue.run_repeating(job_callback, interval=interval, first=first_run, name="claude_watch_monitor")
    LOGGER.info("Claude watcher scheduled every %ss (first run in %ss)", interval, first_run)


def _discover_session_names(manager: SessionManager) -> List[str]:
    panes = list_panes(config_tmux=manager.config_tmux)
    names = {
        pane["session_name"]
        for pane in panes
        if (pane.get("window_name") or "").strip().lower() == "claude"
    }
    return sorted(names)


def _looks_waiting_text(response: Optional[str]) -> Optional[str]:
    if not response:
        return None

    response = response.strip()
    if not response:
        return None

    lines = [line.strip() for line in response.splitlines() if line.strip()]
    if not lines:
        return None

    option_lines = sum(1 for line in lines if _OPTION_LINE.match(line))
    trailing_question = any(line.endswith("?") for line in lines[-3:])
    lower = response.lower()
    has_wait_phrase = any(phrase in lower for phrase in _WAITING_PHRASES)

    if option_lines >= 2 or (option_lines >= 1 and trailing_question) or has_wait_phrase:
        return response
    return None


def _trim(text: str, limit: int) -> str:
    text = text.strip()
    if limit <= 1 or len(text) <= limit:
        return text[:limit]
    return text[: limit - 1].rstrip() + "…"


def _build_message(session_name: str, last_prompt: Optional[str], pending_response: str, cfg: dict) -> str:
    max_chars = cfg.get("max_notification_chars", _DEFAULT_MAX_MESSAGE_CHARS)
    prompt_limit = min(800, max_chars // 2)
    summary_prompt = _trim(last_prompt or "", prompt_limit)
    summary_response = _trim(pending_response, max_chars)

    parts = [
        f"Claude needs input in session '{session_name}'.",
    ]
    if summary_prompt:
        parts.append(f"Last prompt:\n{summary_prompt}")
    parts.append(f"Claude:\n{summary_response}")
    parts.append(f"Reply from Telegram: /claude {session_name} send <message>")
    return "\n\n".join(parts)


def _last_user_prompt(messages: List[Message]) -> Optional[str]:
    for message in reversed(messages):
        if message.role == "user" and message.content:
            return message.content
    return None


async def _notify(bot, chat_ids: List[int], message: str):
    for chat_id in chat_ids:
        try:
            await bot.send_message(chat_id=chat_id, text=message)
        except Exception as exc:
            LOGGER.exception("Failed to send Telegram alert to %s: %s", chat_id, exc)


async def monitor_claude_sessions(
    context: ContextTypes.DEFAULT_TYPE,
    manager: SessionManager,
    config: dict,
    watcher_cfg: dict,
    state: Dict[str, str],
):
    chat_ids = watcher_cfg.get("chat_ids") or config.get("telegram", {}).get("allowed_user_ids") or []
    if not chat_ids:
        LOGGER.debug("No Telegram chat IDs configured for watcher; skipping run")
        return

    try:
        session_names = _discover_session_names(manager)
    except Exception as exc:
        LOGGER.exception("Failed to list tmux panes: %s", exc)
        return

    for session_name in session_names:
        try:
            session = manager.get_session(session_name)
            messages = session.get_messages()
        except Exception as exc:
            LOGGER.exception("Failed to inspect session %s: %s", session_name, exc)
            continue

        if not messages:
            if session_name in state:
                state.pop(session_name, None)
            continue

        last_message = messages[-1]
        if last_message.role != "claude":
            if session_name in state:
                state.pop(session_name, None)
            continue

        pending_text = _looks_waiting_text(last_message.content)
        if not pending_text:
            if session_name in state:
                state.pop(session_name, None)
            continue

        if state.get(session_name) == pending_text:
            continue

        last_prompt = _last_user_prompt(messages[:-1])
        state[session_name] = pending_text
        message = _build_message(session_name, last_prompt, pending_text, watcher_cfg)
        try:
            await _notify(context.bot, chat_ids, message)
            LOGGER.info("Sent Telegram alert for session %s", session_name)
        except Exception as exc:
            LOGGER.exception("Failed to send Telegram alert for %s: %s", session_name, exc)
