# kitdev/core/settings.py

from kitdev.core import state

NAMESPACE = "settings"

DEFAULTS = {
    "lang": "es",
    "timezone": "UTC",
    "pm_enabled": False,
    "pm_mode": "bot",  # "bot": chat del bot, "log": grupo de logs
    "welcome_text": None,
    "welcome_media": None,  # {"type": "photo" | "video" | "animation", "path": "..."}
    "alive_text": None,
    "alive_media": None,
    "spam_enabled": False,
    "spam_scripts": ["zh", "ar", "ru"],
    "spam_text": None,
    "pm_off_text": None,
    "pm_limit_text": None,
    "pm_sent_text": None,
}

DEFAULT_ALIVE = (
    "{e:alive} <b>KitDev está vivo</b>\n\n"
    "{e:uptime} Uptime: <code>{uptime}</code>\n"
    "{e:python} Python: <code>{python}</code>\n"
    "{e:kurigram} Kurigram: <code>{kurigram}</code>"
)


def get(key):
    return state.load().get(NAMESPACE, {}).get(key, DEFAULTS[key])


def put(key, value):
    data = state.load()
    data.setdefault(NAMESPACE, {})[key] = value
    state.save(data)


def reset(key):
    data = state.load()
    if data.get(NAMESPACE, {}).pop(key, None) is not None:
        state.save(data)