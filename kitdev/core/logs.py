# kitdev/core/logs.py

import json
import logging
from pathlib import Path

from kitdev.config import LOG_CHAT_ID
from kitdev.core.client import app

log = logging.getLogger("kitdev")

STATE_FILE = Path("data/state.json")
GROUP_TITLE = "KitDev Logs"


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("pyrogram").setLevel(logging.WARNING)


def _load_state():
    try:
        return json.loads(STATE_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_state(state):
    STATE_FILE.parent.mkdir(exist_ok=True)
    STATE_FILE.write_text(json.dumps(state))


async def get_log_chat():
    if LOG_CHAT_ID:
        return LOG_CHAT_ID
    state = _load_state()
    if "log_chat_id" in state:
        return state["log_chat_id"]
    chat = await app.create_supergroup(GROUP_TITLE, "Logs automáticos de KitDev")
    state["log_chat_id"] = chat.id
    _save_state(state)
    log.info("Supergrupo de logs creado: %s", chat.id)
    return chat.id


async def send_log(text):
    try:
        chat_id = await get_log_chat()
        await app.send_message(chat_id, text)
    except Exception as e:
        log.warning("No se pudo enviar el log a Telegram: %s", e)