# kitdev/plugins/alive.py

import html
import platform
import re
import time
from pathlib import Path

from pyrogram import __version__ as KURIGRAM_VERSION

from kitdev import __version__
from kitdev.core import settings, store, tz
from kitdev.core.decorators import cmd
from kitdev.core.emoji import EMOJIS, e, is_premium
from kitdev.core.i18n import t

START = time.time()
EMOJI_TAG = re.compile(r"\{e:([A-Za-z0-9_]+)\}")
CUSTOM_EMOJI = re.compile(r'<emoji id="\d+">(.*?)</emoji>', re.S)


def fmt(seconds):
    d, r = divmod(int(seconds), 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    return f"{d}d {h}h {m}m {s}s"


async def render(client, template):
    """Sustituye las variables y los emojis ({e:nombre}) del texto de .alive."""
    me = await client.get_me()
    text = EMOJI_TAG.sub(lambda m: e(m.group(1)) if m.group(1) in EMOJIS else "", template)
    if not is_premium():
        # Sin Telegram Premium se deja el emoji normal
        text = CUSTOM_EMOJI.sub(r"\1", text)
    values = {
        "uptime": fmt(time.time() - START),
        "python": platform.python_version(),
        "kurigram": KURIGRAM_VERSION,
        "db": store.db_label(),
        "version": __version__,
        "name": " ".join(filter(None, [me.first_name, me.last_name])).strip(),
        "username": f"@{me.username}" if me.username else "",
        "time": tz.local_time(),
    }
    for key, value in values.items():
        text = text.replace("{" + key + "}", html.escape(str(value)))
    return text


@cmd("alive", "Muestra el estado del userbot")
async def alive(client, message):
    template = settings.get("alive_text") or t("alive.default_text")
    text = await render(client, template)
    media = settings.get("alive_media")
    if media and Path(media["path"]).exists():
        senders = {
            "photo": client.send_photo,
            "video": client.send_video,
            "animation": client.send_animation,
        }
        sender = senders[media["type"]]
        if len(text) <= 1000:
            await sender(message.chat.id, media["path"], caption=text)
        else:
            await sender(message.chat.id, media["path"])
            await client.send_message(message.chat.id, text)
        await message.delete()
        return
    await message.edit_text(text)