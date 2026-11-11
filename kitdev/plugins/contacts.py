# kitdev/plugins/contacts.py

from pyrogram import filters
from pyrogram.handlers import MessageHandler

from kitdev.core import contacts
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS
from kitdev.core.errors import safe

GROUP_NUM = 10  # grupo propio (el 5, 8 y 9 ya los usan gban, el reenvío y AFK): en un grupo solo corre el primer manejador que coincide


@safe("guardar contactos", reply=None)
async def _on_private(client, message):
    user = message.from_user
    if user is None or user.is_bot or user.is_self or getattr(user, "is_support", False):
        return
    await contacts.capture(client, user, "pm")


_handler = MessageHandler(_on_private, filters.private & filters.incoming & ~filters.me)
app.add_handler(_handler, group=GROUP_NUM)
HANDLERS.setdefault(__name__, []).append(_handler)
