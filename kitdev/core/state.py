# kitdev/core/state.py

import json
from pathlib import Path

STATE_FILE = Path("data/state.json")


def load():
    try:
        return json.loads(STATE_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save(data):
    STATE_FILE.parent.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(data))