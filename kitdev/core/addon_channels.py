"""Persistent custom channel registry. Only owner-authorized callers may mutate it."""
from kitdev.core import state

KEY = "addon_custom_channels"

def channels():
    return state.load().get(KEY, {})

def _id(chat_id):
    if isinstance(chat_id, bool) or not isinstance(chat_id, int) or chat_id >= 0:
        raise ValueError("Expected resolved Telegram channel ID")
    return str(chat_id)

def register(chat_id, title, official_id):
    key = _id(chat_id)
    if key == _id(official_id):
        raise ValueError("Official channel cannot be registered as custom")
    data = state.load()
    registry = data.setdefault(KEY, {})
    if key in registry:
        raise ValueError("Channel already registered")
    registry[key] = {"title": str(title)[:128], "auto": False}
    state.save(data)

def set_auto(chat_id, enabled):
    if not isinstance(enabled, bool):
        raise ValueError("Expected explicit boolean")
    data = state.load()
    data[KEY][_id(chat_id)]["auto"] = enabled
    state.save(data)

def remove(chat_id):
    data = state.load()
    removed = data.get(KEY, {}).pop(_id(chat_id), None)
    if removed is not None:
        state.save(data)
    return removed is not None


TRACK_KEY = "addons_custom_sources"


def tracked():
    return state.load().get(TRACK_KEY, {})


def mark_removed(name):
    data = state.load()
    record = data.get(TRACK_KEY, {}).get(name)
    if record is not None:
        record["removed"] = True
        state.save(data)


def record(name, chat_id, stamp, digest):
    data = state.load()
    data.setdefault(TRACK_KEY, {})[name] = {
        **stamp, "channel_id": _id(chat_id), "sha256": digest,
    }
    state.save(data)
