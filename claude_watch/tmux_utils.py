import os
import shlex
import subprocess
import time
from typing import Dict, List, Optional


def _tmux_base_cmd(config_tmux: Optional[dict] = None):
    cmd = ["tmux"]
    socket = None
    if config_tmux:
        socket = config_tmux.get("socket")
    socket = socket or os.environ.get("TMUX_SOCKET")
    if socket:
        cmd += ["-S", socket]
    return cmd


def run_tmux(cmd_args, config_tmux=None) -> str:
    cmd = _tmux_base_cmd(config_tmux) + cmd_args
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"tmux command failed: {' '.join(cmd)}\n{result.stderr}")
    return result.stdout


def capture_pane(target: str, lines: int = 800, config_tmux=None) -> str:
    start = f"-{lines}"
    return run_tmux(["capture-pane", "-p", "-J", "-t", target, "-S", start], config_tmux=config_tmux)


def send_prompt(target: str, prompt: str, config_tmux=None):
    run_tmux(["send-keys", "-t", target, "-l", "--", prompt], config_tmux=config_tmux)
    time.sleep(0.1)
    run_tmux(["send-keys", "-t", target, "Enter"], config_tmux=config_tmux)


def list_panes(config_tmux=None) -> List[Dict[str, str]]:
    fmt = "#{session_name}\t#{window_index}\t#{pane_index}\t#{pane_title}\t#{window_name}\t#{pane_current_command}"
    output = run_tmux(["list-panes", "-a", "-F", fmt], config_tmux=config_tmux)
    #output = run_tmux(["ls", fmt], config_tmux=config_tmux)
    panes = []
    for line in output.strip().splitlines():
        parts = line.split("\t")
        if len(parts) != 6:
            continue
        session_name, window_index, pane_index, pane_title, window_name, current_cmd = parts
        panes.append(
            {
                "session_name": session_name,
                "window_index": int(window_index),
                "pane_index": int(pane_index),
                "pane_title": pane_title,
                "window_name": window_name,
                "current_command": current_cmd,
            }
        )

    return panes
