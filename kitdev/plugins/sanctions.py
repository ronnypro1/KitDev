# kitdev/plugins/sanctions.py

from pyrogram import filters
from pyrogram.handlers import ChatMemberUpdatedHandler, MessageHandler, RawUpdateHandler

from kitdev.core import sanctions, settings
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS
from kitdev.core.errors import safe

GROUP_NUM = 12  # eventos de miembro (el 5, 8, 9, 10 y 11 ya están en uso)
GROUP_RAW = 13  # novedades de Telegram: vigila tus derechos en cada supergrupo
GROUP_SERVICE = 14  # mensajes de servicio «X sacó a Y»


@safe("avisos de sanciones", reply=None)
async def _on_member(client, update):
    if settings.get("sanc_enabled"):
        await sanctions.notify(client, update)


@safe("avisos de sanciones (estado)", reply=None)
async def _on_raw(client, update, users, chats):
    if settings.get("sanc_enabled"):
        await sanctions.on_raw(client, update, users, chats)


@safe("avisos de sanciones (mensaje)", reply=None)
async def _on_service(client, message):
    if settings.get("sanc_enabled"):
        await sanctions.on_service(client, message)


_handler = ChatMemberUpdatedHandler(_on_member)
_raw_handler = RawUpdateHandler(_on_raw)
_service_handler = MessageHandler(_on_service, filters.left_chat_member)
app.add_handler(_handler, group=GROUP_NUM)
app.add_handler(_raw_handler, group=GROUP_RAW)
app.add_handler(_service_handler, group=GROUP_SERVICE)
HANDLERS.setdefault(__name__, []).extend([_handler, _raw_handler, _service_handler])
