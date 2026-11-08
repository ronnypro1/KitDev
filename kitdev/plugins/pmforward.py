# kitdev/plugins/pmforward.py

from pyrogram import filters
from pyrogram.handlers import MessageHandler

from kitdev.core import pmforward, settings
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS
from kitdev.core.errors import safe

GROUP_NUM = 8  # grupo de manejadores propio: no estorba a PM Permit ni a los comandos


@safe("reenvío de privados", reply=None)
async def _on_private(client, message):
    user = message.from_user
    if not settings.get("pmf_enabled") or user is None:
        return
    if user.is_bot or user.is_self or getattr(user, "is_support", False):
        return
    await pmforward.forward(client, message)


_handler = MessageHandler(_on_private, filters.private & filters.incoming & ~filters.me)
app.add_handler(_handler, group=GROUP_NUM)
HANDLERS.setdefault(__name__, []).append(_handler)
