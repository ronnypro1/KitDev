# kitdev/plugins/sanctions.py

from pyrogram.handlers import ChatMemberUpdatedHandler

from kitdev.core import sanctions, settings
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS
from kitdev.core.errors import safe

GROUP_NUM = 12  # grupo de manejadores propio (el 5, 8, 9, 10 y 11 ya están en uso)


@safe("avisos de sanciones", reply=None)
async def _on_member(client, update):
    if settings.get("sanc_enabled"):
        await sanctions.notify(client, update)


_handler = ChatMemberUpdatedHandler(_on_member)
app.add_handler(_handler, group=GROUP_NUM)
HANDLERS.setdefault(__name__, []).append(_handler)
