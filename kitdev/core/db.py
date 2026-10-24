# kitdev/core/db.py

from kitdev.core import state

NAMESPACE = "db"


def get_key(key, default=None):
    return state.load().get(NAMESPACE, {}).get(key, default)


def set_key(key, value):
    data = state.load()
    data.setdefault(NAMESPACE, {})[key] = value
    state.save(data)


def del_key(key):
    data = state.load()
    removed = data.get(NAMESPACE, {}).pop(key, None) is not None
    if removed:
        state.save(data)
    return removed


def all_keys():
    return sorted(state.load().get(NAMESPACE, {}))