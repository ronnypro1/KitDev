# kitdev/core/state.py

import json
import os
from pathlib import Path

STATE_FILE = Path("data/state.json")


def load():
    try:
        os.chmod(STATE_FILE, 0o600)
    except OSError:
        pass
    try:
        return json.loads(STATE_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save(data):
    STATE_FILE.parent.mkdir(exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, STATE_FILE)