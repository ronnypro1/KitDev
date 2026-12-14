# kitdev/plugins/pmforward.py

from pyrogram import filters
from pyrogram.handlers import MessageHandler

from kitdev.core import pmforward, settings
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS
from kitdev.core.errors import safe

GROUP_NUM = 8  # grupo de manejadores propio: no estorba a PM Permit ni a los comandos
GROUP_NUM_MENTIONS = 11  # menciones y respuestas en grupos (el 5, 8, 9 y 10 ya están en uso)


@safe("reenvío de privados", reply=None)
async def _on_private(client, message):
    user = message.from_user
    if not settings.get("pmf_enabled") or user is None:
        return
    if user.is_bot or user.is_self or getattr(user, "is_support", False):
        return
    await pmforward.forward(client, message)


@safe("reenvío de menciones", reply=None)
async def _on_group(client, message):
    user = message.from_user
    if not settings.get("gmf_enabled") or user is None or message.chat.type not in pmforward.GROUP_TYPES:
        return
    if user.is_bot or user.is_self or getattr(user, "is_support", False) or message.service:
        return
    reply = message.reply_to_message
    if reply and reply.from_user and reply.from_user.is_self:
        kind = "reply"
    elif message.mentioned:
        kind = "mention"
    else:
        return
    await pmforward.forward_mention(client, message, kind)


_handler = MessageHandler(_on_private, filters.private & filters.incoming & ~filters.me)
app.add_handler(_handler, group=GROUP_NUM)
HANDLERS.setdefault(__name__, []).append(_handler)

_group_handler = MessageHandler(
    _on_group, filters.incoming & ~filters.me & ~filters.private & (filters.mentioned | filters.reply)
)
app.add_handler(_group_handler, group=GROUP_NUM_MENTIONS)
HANDLERS[__name__].append(_group_handler)
