# kitdev/plugins/dev.py

import asyncio
import html
import re

from kitdev.core import cmdprefix
from kitdev.core import db
from kitdev.core.decorators import cmd
from kitdev.core.i18n import t
from kitdev.core.devmode import (
    UNLOCK_SECONDS,
    blocked_seconds,
    dev_only,
    enabled,
    is_unlocked,
    lock,
    locked_text,
    remaining,
    try_unlock,
)
from kitdev.core.logs import send_log

KEY_RE = re.compile(r"[A-Za-z0-9_.-]{1,64}")
MAX_VALUE = 3500


def _minutes(seconds):
    return max(1, -(-seconds // 60))


@cmd("dev", "Activa o desactiva el modo dev con tu clave")
async def dev_cmd(client, message):
    parts = message.text.split(None, 1)
    arg = parts[1].strip() if len(parts) > 1 else ""

    if not enabled():
        await message.edit_text(locked_text())
        return

    if not arg:
        if is_unlocked():
            text = t("dev.active", minutes=_minutes(remaining()))
        else:
            text = locked_text()
        await message.edit_text(text)
        return

    if arg.lower() == "off":
        lock()
        await message.edit_text(t("dev.off"))
        await send_log(client, "🔒 **Modo dev desactivado**")
        return

    try:
        await message.delete()  # la clave no debe quedarse en el chat
    except Exception:
        pass

    result = try_unlock(arg)
    if result == "ok":
        text = t("dev.on", minutes=UNLOCK_SECONDS // 60)
        await send_log(client, "🔓 **Modo dev activado**")
    elif result == "blocked":
        text = t("dev.blocked", minutes=_minutes(blocked_seconds()))
        await send_log(client, "⛔ **Modo dev bloqueado** por intentos fallidos")
    else:
        text = t("dev.wrong")
    note = await client.send_message(message.chat.id, text)
    await asyncio.sleep(4)
    await note.delete()


@cmd("setdb", "Guarda un valor: .setdb clave valor (dev)")
@dev_only
async def setdb(client, message):
    parts = message.text.split(None, 2)
    if len(parts) < 3 or not KEY_RE.fullmatch(parts[1]):
        await message.edit_text(t("dev.setdb_usage", prefix=cmdprefix.current()))
        return
    key, value = parts[1], parts[2]
    if len(value) > MAX_VALUE:
        await message.edit_text(t("dev.too_long", max=MAX_VALUE))
        return
    db.set_key(key, value)
    await message.edit_text(t("dev.saved", key=html.escape(key)))


@cmd("getdb", "Muestra un valor: .getdb clave (dev)")
@dev_only
async def getdb(client, message):
    parts = message.text.split(None, 1)
    if len(parts) < 2:
        await message.edit_text(t("dev.getdb_usage", prefix=cmdprefix.current()))
        return
    key = parts[1].strip()
    value = db.get_key(key)
    if value is None:
        text = t("dev.missing", key=html.escape(key))
    else:
        text = f"<code>{html.escape(key)}</code> = <code>{html.escape(str(value))}</code>"
    await message.edit_text(text)


@cmd("deldb", "Elimina una clave: .deldb clave (dev)")
@dev_only
async def deldb(client, message):
    parts = message.text.split(None, 1)
    if len(parts) < 2:
        await message.edit_text(t("dev.deldb_usage", prefix=cmdprefix.current()))
        return
    key = parts[1].strip()
    if db.del_key(key):
        await message.edit_text(t("dev.deleted", key=html.escape(key)))
    else:
        await message.edit_text(t("dev.missing", key=html.escape(key)))


@cmd("listdb", "Lista las claves guardadas (dev)")
@dev_only
async def listdb(client, message):
    keys = db.all_keys()
    if not keys:
        await message.edit_text(t("dev.empty"))
        return
    lines = [f"• <code>{html.escape(k)}</code>" for k in keys[:80]]
    extra = "\n" + t("more", count=len(keys) - 80) if len(keys) > 80 else ""
    await message.edit_text(t("dev.keys_title", count=len(keys)) + "\n\n" + "\n".join(lines) + extra)