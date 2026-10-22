# kitdev/plugins/botfoto.py

from kitdev.core.assistant import get_assistant, set_avatar
from kitdev.core.decorators import cmd


@cmd("botfoto", "Cambia la foto del bot asistente por una al azar")
async def botfoto(client, message):
    _, username = await get_assistant(client)
    if not username:
        await message.edit_text("No hay bot asistente configurado.")
        return
    await message.edit_text("Cambiando la foto del bot...")
    ok = await set_avatar(client, username)
    await message.edit_text(
        "Foto del bot actualizada." if ok else "No se pudo cambiar la foto del bot."
    )