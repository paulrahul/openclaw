from typing import Dict

from .claude_session import ClaudeSession
from .tmux_utils import list_panes


class SessionManager:
    def __init__(self, config):
        self.config = config
        self.capture_lines = config.get("options", {}).get("capture_lines", 1200)
        self.config_tmux = config.get("tmux")
        self.overrides: Dict[str, str] = config.get("sessions", {}) or {}

    def _auto_discover(self, name: str) -> str:
        if ":" in name or "." in name:
            return name

        panes = list_panes(config_tmux=self.config_tmux)
        session_panes = [p for p in panes if p["session_name"] == name]
        if not session_panes:
            raise ValueError(f"No tmux session named '{name}' found.")

        claude_panes = [p for p in session_panes if p.get("window_name", "").strip().lower() == "claude"]
        if not claude_panes:
            raise ValueError(f"No pane titled 'claude' found inside tmux session '{name}'.")

        pane = sorted(claude_panes, key=lambda p: (p["window_index"], p["pane_index"]))[0]
        return f"{pane['session_name']}:{pane['window_index']}.{pane['pane_index']}"

    def resolve_target(self, name: str) -> str:
        if name in self.overrides:
            return self.overrides[name]
        return self._auto_discover(name)

    def get_session(self, name: str) -> ClaudeSession:
        target = self.resolve_target(name)
        return ClaudeSession(
            name=name,
            target=target,
            config_tmux=self.config_tmux,
            capture_lines=self.capture_lines,
        )
