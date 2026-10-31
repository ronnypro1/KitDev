# kitdev/plugins/id.py

from kitdev.core.decorators import cmd
from kitdev.core.i18n import t


@cmd("id", "Muestra el ID del chat y del usuario")
async def id_cmd(client, message):
    text = t("id.chat", id=message.chat.id)
    reply = message.reply_to_message
    if reply and reply.from_user:
        text += "\n" + t("id.user", id=reply.from_user.id)
    elif message.from_user:
        text += "\n" + t("id.you", id=message.from_user.id)
    await message.edit_text(text)
