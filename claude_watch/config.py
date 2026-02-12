import os
from pathlib import Path
from typing import Any, Dict

import yaml

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


def load_config() -> Dict[str, Any]:
    custom_path = os.environ.get("CLAUDE_WATCH_CONFIG")
    if custom_path:
        config_path = Path(custom_path).expanduser()
    else:
        config_path = DEFAULT_CONFIG_PATH

    if not config_path.exists():
        raise FileNotFoundError(
            f"Config file not found at {config_path}. Copy config.sample.yaml and set CLAUDE_WATCH_CONFIG."
        )

    with config_path.open() as f:
        return yaml.safe_load(f)
