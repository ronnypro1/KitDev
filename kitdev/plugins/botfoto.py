# kitdev/plugins/botfoto.py

from kitdev.core.assistant import get_assistant, set_avatar
from kitdev.core.decorators import cmd
from kitdev.core.i18n import t


@cmd("botfoto", "Cambia la foto del bot asistente por una al azar")
async def botfoto(client, message):
    _, username = await get_assistant(client)
    if not username:
        await message.edit_text(t("botfoto.no_bot"))
        return
    await message.edit_text(t("botfoto.changing"))
    ok = await set_avatar(client, username)
    await message.edit_text(t("botfoto.ok") if ok else t("botfoto.fail"))
