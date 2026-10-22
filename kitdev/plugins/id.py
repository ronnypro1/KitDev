# kitdev/plugins/id.py

from kitdev.core.decorators import cmd


@cmd("id", "Muestra el ID del chat y del usuario")
async def id_cmd(client, message):
    text = f"**Chat ID:** `{message.chat.id}`"
    reply = message.reply_to_message
    if reply and reply.from_user:
        text += f"\n**Usuario ID:** `{reply.from_user.id}`"
    elif message.from_user:
        text += f"\n**Tu ID:** `{message.from_user.id}`"
    await message.edit_text(text)