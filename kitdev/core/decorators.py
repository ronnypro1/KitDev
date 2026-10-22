# kitdev/core/decorators.py

from pyrogram import filters
from kitdev.config import PREFIX
from kitdev.core.client import app

HELP = {}


def cmd(name, desc=""):
    HELP[name] = desc

    def decorator(func):
        return app.on_message(
            filters.me & filters.command(name, prefixes=PREFIX)
        )(func)

    return decorator