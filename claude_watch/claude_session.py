import time
from typing import List, Optional

from .claude_parser import (
    Exchange,
    Message,
    last_claude_message,
    last_exchange,
    last_message,
    parse_messages,
)
from .tmux_utils import capture_pane, send_prompt


class ClaudeSession:
    def __init__(self, name: str, target: str, config_tmux=None, capture_lines: int = 1200):
        self.name = name
        self.target = target
        self.capture_lines = capture_lines
        self.config_tmux = config_tmux

    def snapshot(self) -> str:
        return capture_pane(self.target, lines=self.capture_lines, config_tmux=self.config_tmux)

    def get_last_exchange(self) -> Optional[Exchange]:
        buffer = self.snapshot()
        return last_exchange(buffer)

    def get_last_message(self) -> Optional[Message]:
        buffer = self.snapshot()
        return last_message(buffer)

    def get_last_claude_message(self) -> Optional[Message]:
        buffer = self.snapshot()
        return last_claude_message(buffer)

    def get_messages(self, limit: Optional[int] = None) -> List[Message]:
        buffer = self.snapshot()
        messages = parse_messages(buffer)
        if limit is not None:
            return messages[-limit:]
        return messages

    def send_prompt_and_wait(self, prompt: str, timeout: int = 180, poll_interval: int = 2):
        before = self.get_last_exchange()
        send_prompt(self.target, prompt, config_tmux=self.config_tmux)

        deadline = time.time() + timeout
        while time.time() < deadline:
            time.sleep(poll_interval)
            latest = self.get_last_exchange()
            if latest and (before is None or latest.response != before.response or latest.prompt != before.prompt):
                return latest
        raise TimeoutError(f"No new Claude response in session '{self.name}' within {timeout}s")
