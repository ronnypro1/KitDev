# kitdev/core/decorators.py

from pyrogram import filters

from kitdev.config import PREFIX
from kitdev.core.client import app
from kitdev.core.errors import safe

HELP = {}


def cmd(name, desc=""):
    HELP[name] = desc

    def decorator(func):
        wrapped = safe(f"{PREFIX}{name}", reply="edit")(func)
        return app.on_message(
            filters.me & filters.command(name, prefixes=PREFIX)
        )(wrapped)

    return decorator